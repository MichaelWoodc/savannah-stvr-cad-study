"""Do Airbnbs get more calls than non-rental homes of the same size?"""
from collections import Counter
from pathlib import Path
import sys,warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from pyproj import Transformer
from shapely.geometry import shape
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from processing.extended_period import load
warnings.simplefilter('ignore');norm=lambda v:str(v).replace(' ','')
PARTY=['Noise / loud parties','Disturbance / nuisance','Fights / physical disturbances']
OUTCOMES={'noise':'Noise / loud parties','party':'Party-house calls\n(noise, disturbance, fights)','other':'All other nuisance\nand crime calls'}
WINDOWS={'2016-2026':None,'2022-2026':'2022-01-01'}
RATIO=5;rng=np.random.default_rng(20261224)

size=pd.read_csv(ROOT/'processed_data/property_size/assessor_property_size.csv',dtype={'pin':str}).set_index('pin')
x=load(measurable_only=True);proj=Transformer.from_crs(4326,32617,always_xy=True)
rows=[]
for f in x['parcels']['features']:
    q=f['properties'];c=shape(f['geometry']).centroid;e,n=proj.transform(c.x,c.y);rows.append(dict(pin=norm(q['pin']),licensed=bool(q['licensed']),e=e,n=n))
p=pd.DataFrame(rows).set_index('pin').join(size,how='inner')
rates=pd.read_csv(ROOT/'parcel_rates.csv',dtype=str);p['multi']=rates.set_index(rates.pin.map(norm)).classification.reindex(p.index).eq('inferred_multifamily')
v=pd.read_csv(ROOT/'processed_data/listing_matches/verified_listing_matches.csv',dtype=str);v['g']=pd.to_numeric(v.current_guests,errors='coerce')
matched=set(v.matched_pin.map(norm));p['guests']=v.groupby(v.matched_pin.map(norm)).g.max().reindex(p.index)
cohort=pd.read_csv(ROOT/'selected_plots_2016_2026/capacity_by_occupancy/parcel_capacity_cohorts.csv',dtype={'pin':str}).set_index('pin').permit_type;p['permit_type']=cohort.reindex(p.index)
p['baths']=p.full_baths+.5*p.half_baths
for w,start in WINDOWS.items():
    z=load(start,measurable_only=True);p['years_'+w]=z['summary']['exposure_years']
    for k,test in [('noise',lambda c:c=='Noise / loud parties'),('party',lambda c:c in PARTY),('other',lambda c:c not in PARTY)]:
        cnt=Counter(norm(r['pin']) for r in z['calls'] if test(r['category']));p[f'{k}_{w}']=p.index.map(lambda i:cnt[i]).astype(float)
known=p.bedrooms.gt(0)&p.full_baths.gt(0)&p.living_area_sq_ft.gt(200)
air=p[known&p.guests.gt(0)].copy();homes=p[known&~p.licensed&~p.index.isin(matched)].copy()
print('Airbnbs with size',len(air),'of',int(p.guests.gt(0).sum()),'| comparison homes',len(homes))

def match(target,pool,area):
    sets={}
    for t in target.itertuples():
        c=pool[(pool.multi==t.multi)&((pool.bedrooms-t.bedrooms).abs()<=1)&((pool.baths-t.baths).abs()<=1)&(np.log(pool.living_area_sq_ft/t.living_area_sq_ft).abs()<=np.log(1.3))]
        dist=np.hypot(c.e-t.e,c.n-t.n)
        if area:keep=(c.zoning==t.zoning)&(dist<=800);c,dist=c[keep],dist[keep]
        if len(c)<2:continue
        score=(c.bedrooms-t.bedrooms).abs()+(c.baths-t.baths).abs()+3*np.log(c.living_area_sq_ft/t.living_area_sq_ft).abs()+(dist/800 if area else 0)
        sets[t.Index]=list(score.nsmallest(RATIO).index)
    return sets
def compare(sets,k,w,B=2000):
    t=p.loc[list(sets),f'{k}_{w}'].to_numpy();c=np.array([p.loc[s,f'{k}_{w}'].mean() for s in sets.values()]);y=p['years_'+w].iloc[0]
    i=rng.integers(0,len(t),(B,len(t)));b=(t[i].sum(1)+.5)/(c[i].sum(1)+.5)
    keep=np.ones(len(t),bool);keep[np.argsort(-t)[:2]]=False;ck=np.sort(c)[:-2] # drop the two busiest on both sides
    return dict(airbnbs=len(t),airbnb_calls=int(t.sum()),comparison_homes=len({h for s in sets.values() for h in s}),airbnb_rate=t.mean()/y*100,home_rate=c.mean()/y*100,ratio=t.sum()/c.sum() if c.sum() else np.nan,ci_low=np.quantile(b,.025),ci_high=np.quantile(b,.975),
        ratio_without_two_busiest=t[keep].mean()/ck.mean() if ck.sum() else np.nan,airbnb_share_any=(t>0).mean(),home_share_any=np.mean([(p.loc[s,f'{k}_{w}']>0).mean() for s in sets.values()]))
GROUPS={'2-4 guests':air.guests.between(1,4),'5-7 guests':air.guests.between(5,7),'8+ guests':air.guests.ge(8),'10+ guests':air.guests.ge(10)}
POOLS={'size':(homes,False),'size_and_area':(homes,True),'size_and_area_no_exemption':(homes[~homes.exemption_on_record],True)}
res=[];balance=[];saved={}
for g,mask in GROUPS.items():
    for pool,(h,area) in POOLS.items():
        s=match(air[mask],h,area);saved[g,pool]=s
        for side,ids in [('Airbnb',list(s)),('homes',[i for q in s.values() for i in q])]:
            balance.append(dict(group=g,matching=pool,side=side,of_airbnbs=int(mask.sum()),n=len(ids),**p.loc[ids,['bedrooms','baths','living_area_sq_ft']].mean().round(2)))
        for w in WINDOWS:
            for k in OUTCOMES:res.append(dict(group=g,matching=pool,window=w,outcome=k,**compare(s,k,w)))
res=pd.DataFrame(res);res.to_csv(OUT/'matched_results.csv',index=False);bal=pd.DataFrame(balance);bal.to_csv(OUT/'match_balance.csv',index=False)
pd.DataFrame([dict(group=g,matching=m,airbnb_pin=a,home_pin=h) for (g,m),s in saved.items() for a,hs in s.items() for h in hs]).to_csv(OUT/'matched_pairs.csv',index=False)
# Second method: one regression on every home, no matching.
q=pd.concat([air,homes]);X=pd.DataFrame(dict(const=1.,log_sqft=np.log(q.living_area_sq_ft),bedrooms=q.bedrooms,baths=q.baths,multi=q.multi*1.),index=q.index)
for lo,hi,name in [(1,4,'2-4 guests'),(5,7,'5-7 guests'),(8,99,'8+ guests')]:X[name]=q.guests.between(lo,hi)*1.
top=q.zoning.value_counts();zone=q.zoning.where(q.zoning.map(top).ge(40),'other');X=pd.concat([X,pd.get_dummies(zone,prefix='z',drop_first=True).astype(float)],axis=1)
block=(q.e//250).astype(int).astype(str)+'_'+(q.n//250).astype(int).astype(str);reg=[]
for w in WINDOWS:
    for k in OUTCOMES:
        fit=sm.GLM(q[f'{k}_{w}'],X,family=sm.families.Poisson()).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(block)[0]})
        for g in ['2-4 guests','5-7 guests','8+ guests']:reg.append(dict(window=w,outcome=k,group=g,ratio=np.exp(fit.params[g]),ci_low=np.exp(fit.params[g]-1.96*fit.bse[g]),ci_high=np.exp(fit.params[g]+1.96*fit.bse[g]),p=fit.pvalues[g]))
reg=pd.DataFrame(reg);reg.to_csv(OUT/'regression_results.csv',index=False)

fig,axes=plt.subplots(1,3,figsize=(16,6))
for ax,(k,label) in zip(axes,OUTCOMES.items()):
    d=res[res.matching.eq('size_and_area')&res.window.eq('2016-2026')&res.outcome.eq(k)&res.group.ne('10+ guests')].reset_index(drop=True);i=np.arange(len(d))
    for off,col,color,name in [(-.2,'airbnb_rate','#d6751a','Airbnb'),(.2,'home_rate','#94a3b8','Similar non-rental homes')]:
        b=ax.bar(i+off,d[col],.38,color=color,label=name);ax.bar_label(b,fmt='%.1f',fontsize=10,padding=2)
    ax.set_xticks(i,[f'{t.group}\n({t.airbnbs} Airbnbs)\n{t.ratio:.1f}x ({t.ci_low:.1f}-{t.ci_high:.1f})' for t in d.itertuples()]);ax.set_title(label);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.margins(y=.12)
axes[0].set_ylabel('Citizen calls per 100 property-years');axes[0].legend(loc='upper left')
fig.suptitle('Airbnbs vs. non-rental homes of the same size and area | Calls at the property',fontsize=14)
fig.text(.5,.01,'Matched on bedrooms, baths, square feet, building type, zoning and distance (within 800 m). 2016-09-27 to 2026-10-16. Range = 95% interval. Associations, not proof of cause.',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.035,1,.98))
for e in ['png','svg']:fig.savefig(OUT/f'airbnb_vs_similar_homes.{e}',dpi=160)
plt.close(fig)
beds=[]
for name,d in [('Airbnb',air),('home',homes)]:
    for lo,hi,l in [(1,1,'1'),(2,2,'2'),(3,3,'3'),(4,4,'4'),(5,99,'5+')]:
        t=d[d.bedrooms.between(lo,hi)];r=dict(side=name,bedrooms=l,n=len(t));r.update({k:t[f'{k}_2016-2026'].sum()/len(t)/t['years_2016-2026'].iloc[0]*100 for k in OUTCOMES});beds.append(r)
beds=pd.DataFrame(beds);beds.to_csv(OUT/'rates_by_assessor_bedrooms.csv',index=False)
fig,axes=plt.subplots(1,3,figsize=(16,5.6))
for ax,(k,label) in zip(axes,OUTCOMES.items()):
    for side,color,name,off in [('Airbnb','#d6751a','Airbnb',8),('home','#64748b','Non-rental home',-16)]:
        d=beds[beds.side.eq(side)].reset_index();ax.plot(d.index,d[k],'o-',color=color,label=name)
        for i,t in d.iterrows():ax.annotate(f'n={t.n}',(i,t[k]),xytext=(0,off),textcoords='offset points',ha='center',fontsize=8,color=color)
    ax.set_xticks(range(5),['1','2','3','4','5+']);ax.set(title=label,xlabel='Bedrooms in county tax records',ylim=(0,None));ax.margins(y=.18);ax.grid(alpha=.2)
axes[0].set_ylabel('Citizen calls per 100 property-years');axes[0].legend(loc='upper left')
fig.suptitle('Calls by bedroom count: Airbnbs vs. non-rental homes (not adjusted for location)',fontsize=14);fig.tight_layout()
for e in ['png','svg']:fig.savefig(OUT/f'calls_by_bedrooms.{e}',dpi=160)
pd.set_option('display.width',250);print(bal.to_string());print(res.round(2).to_string());print(reg.round(2).to_string());print(beds.round(1).to_string())
