"""Airbnbs by guest capacity against non-rental homes with the same number of bedrooms."""
from collections import Counter
from pathlib import Path
import sys
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from processing.extended_period import load
norm=lambda v:str(v).replace(' ','');rng=np.random.default_rng(20261224);B=2000
OUTCOMES={'noise':('Noise / loud parties',['Noise / loud parties']),'party':('Party-house calls (noise, disturbance, fights)',['Noise / loud parties','Disturbance / nuisance','Fights / physical disturbances'])}
x=load(measurable_only=True);years=x['summary']['exposure_years']
p=pd.DataFrame([dict(pin=norm(f['properties']['pin']),licensed=bool(f['properties']['licensed']),multi=f['properties']['classification']=='inferred_multifamily') for f in x['parcels']['features']]).set_index('pin')
p=p.join(pd.read_csv(ROOT/'processed_data/property_size/assessor_property_size.csv',dtype={'pin':str}).set_index('pin')[['bedrooms']])
v=pd.read_csv(ROOT/'processed_data/listing_matches/verified_listing_matches.csv',dtype=str);v['pin']=v.matched_pin.map(norm)
p['guests']=pd.to_numeric(v.current_guests,errors='coerce').groupby(v.pin).max().reindex(p.index)
for k,(_,cats) in OUTCOMES.items():
    c=Counter(norm(r['pin']) for r in x['calls'] if r['category'] in cats);p[k]=[c[i] for i in p.index]
p['listed_beds']=pd.to_numeric(v.current_bedrooms,errors='coerce').groupby(v.pin).max().reindex(p.index)
p=p[p.bedrooms.gt(0)].copy();p['beds']=p.bedrooms.clip(upper=6).astype(int)
p['cell']=p.beds.astype(str)+np.where(p.multi,'m','')  # same bedrooms, and multi-unit buildings only against multi-unit buildings
air=p[p.guests.gt(0)];homes=p[~p.licensed&~p.index.isin(set(v.pin))]
ok=homes.cell.value_counts();ok=set(ok[ok>=10].index);print('Airbnbs',len(air),'| homes',len(homes),'| Airbnbs without 10 comparison homes',int((~air.cell.isin(ok)).sum()))
air=air[air.cell.isin(ok)];pools={c:g for c,g in homes.groupby('cell') if c in ok}
def compare(a,k):
    n=len(a);mix=a.cell.value_counts();y=a[k].to_numpy(float)
    home=sum(m*pools[c][k].mean() for c,m in mix.items())/n
    # Resample both sides.
    cells=list(mix.index);code=pd.Categorical(a.cell,categories=cells).codes
    pick=rng.integers(0,n,(B,n));rental=y[pick].mean(1)
    base=np.zeros(B)
    for j,c in enumerate(cells):
        h=pools[c][k].to_numpy(float);base+=(code[pick]==j).mean(1)*rng.poisson(1,(B,len(h))).dot(h)/len(h)
    ratio=(rental+.5/n)/(base+.5/n);s=np.sort(y)[:-2]
    return dict(airbnbs=n,comparison_homes=sum(len(pools[c]) for c in cells),airbnb_calls=int(y.sum()),airbnb_rate=y.mean()/years*100,airbnb_low=np.quantile(rental,.025)/years*100,airbnb_high=np.quantile(rental,.975)/years*100,
        home_rate=home/years*100,ratio=y.mean()/home if home else np.nan,ci_low=np.quantile(ratio,.025),ci_high=np.quantile(ratio,.975),ratio_without_two_busiest=s.mean()/home if home and len(s) else np.nan)
rows=[]
for k in OUTCOMES:
    for m in range(2,15):rows.append(dict(chart='guests',outcome=k,group=m,**compare(air[air.guests>=m],k)))
    for b in range(1,7):
        q=air[air.beds.eq(b)]
        for name,a in [('all',q),('typical',q[q.guests<=2*b+1]),('packed',q[q.guests>2*b+1])]:
            if len(a)>=10:rows.append(dict(chart='bedrooms_'+name,outcome=k,group=b,**compare(a,k)))
    # All bedroom counts together, with other cutoffs and the listing's own bedroom count as checks.
    for name,beds,extra in [('2_per_bedroom_plus_1',air.bedrooms,1),('2_per_bedroom',air.bedrooms,0),('2_per_bedroom_plus_2',air.bedrooms,2),('listing_bedrooms_plus_1',air.listed_beds.where(air.listed_beds>0),1)]:
        over=air.guests>2*beds+extra;known=beds.notna()
        rows.append(dict(chart='within_'+name,outcome=k,group=0,**compare(air[known&~over],k)));rows.append(dict(chart='over_'+name,outcome=k,group=0,**compare(air[known&over],k)))
r=pd.DataFrame(rows);r.to_csv(OUT/'results.csv',index=False)
O,G='#d6751a','#64748b'
fig,axes=plt.subplots(1,2,figsize=(16,6.5))
for ax,(k,(title,_)) in zip(axes,OUTCOMES.items()):
    d=r[r.chart.eq('guests')&r.outcome.eq(k)]
    ax.fill_between(d.group,d.airbnb_low,d.airbnb_high,color=O,alpha=.13,lw=0,label='95% range');ax.plot(d.group,d.airbnb_rate,'o-',color=O,lw=2,label='Airbnbs');ax.plot(d.group,d.home_rate,'s--',color=G,lw=2,label='Non-rental homes with the same bedrooms')
    ax.set_xticks(d.group,[f'{t.group}+\n{t.ratio:.1f}x\nn={t.airbnbs}' for t in d.itertuples()],fontsize=9);ax.set(title=title,xlabel='Advertised guests (each point includes all larger rentals)',ylim=(0,None));ax.grid(axis='y',alpha=.2);ax.spines[['top','right']].set_visible(False);ax.legend(loc='upper left',frameon=False)
axes[0].set_ylabel('Citizen calls per 100 property-years')
fig.suptitle('Airbnbs by guest capacity vs. non-rental homes with the same number of bedrooms',fontsize=14)
fig.text(.5,.01,'x = Airbnb rate divided by same-bedroom home rate. n = Airbnbs. 2016-09-27 to 2026-10-16. Homes sharing an address (mostly condos) left out. Associations, not proof of cause.',ha='center',fontsize=9)
fig.tight_layout(rect=(0,.035,1,.98))
for e in ['png','svg']:fig.savefig(OUT/f'guests_vs_same_bedrooms.{e}',dpi=160)
plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(16,6.5))
for ax,(k,(title,_)) in zip(axes,OUTCOMES.items()):
    d=r[r.chart.eq('bedrooms_all')&r.outcome.eq(k)].reset_index(drop=True);i=np.arange(len(d))
    for off,col,color,name in [(-.2,'airbnb_rate',O,'Airbnbs'),(.2,'home_rate','#94a3b8','Non-rental homes with the same bedrooms')]:
        b=ax.bar(i+off,d[col],.38,color=color,label=name);ax.bar_label(b,fmt='%.1f',padding=2)
    ax.set_xticks(i,[f"{t.group}{'+' if t.group==6 else ''} bed\n({t.airbnbs} Airbnbs)\n{t.ratio:.1f}x ({t.ci_low:.1f}-{t.ci_high:.1f})" for t in d.itertuples()],fontsize=9);ax.set_title(title);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.spines[['top','right']].set_visible(False);ax.margins(y=.15);ax.legend(loc='upper left',frameon=False)
axes[0].set_ylabel('Citizen calls per 100 property-years');fig.suptitle('Airbnbs vs. non-rental homes, by number of bedrooms',fontsize=14)
fig.text(.5,.01,'Bedrooms from 2025 county tax records. Range = 95% interval. 2016-09-27 to 2026-10-16. Homes sharing an address (mostly condos) left out. Associations, not proof of cause.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.035,1,.98))
for e in ['png','svg']:fig.savefig(OUT/f'same_bedrooms.{e}',dpi=160)
plt.close(fig)
fig,axes=plt.subplots(1,2,figsize=(16,6.8))
for ax,(k,(title,_)) in zip(axes,OUTCOMES.items()):
    q=r[r.outcome.eq(k)].set_index(['chart','group']);ticks=[]
    for i,(b,lab) in enumerate([(0,'All'),(2,'2 bed'),(3,'3 bed'),(4,'4 bed'),(6,'6+ bed')]):
        t=q.loc[('within_2_per_bedroom_plus_1',0) if b==0 else ('bedrooms_typical',b)];o=q.loc[('over_2_per_bedroom_plus_1',0) if b==0 else ('bedrooms_packed',b)]
        home=(t.home_rate*t.airbnbs+o.home_rate*o.airbnbs)/(t.airbnbs+o.airbnbs)
        for off,val,color,name in [(-.27,home,'#94a3b8','Non-rental homes, same bedrooms'),(0,t.airbnb_rate,'#1d5fb8','Airbnb, up to 2 guests per bedroom + 1'),(.27,o.airbnb_rate,O,'Airbnb, more guests than that')]:
            z=ax.bar(i+off,val,.25,color=color,label=name if i==0 else None);ax.bar_label(z,fmt='%.1f',padding=2,fontsize=9)
        ticks.append(f'{lab}\n{t.airbnbs} / {o.airbnbs} Airbnbs\n{o.ratio:.1f}x ({o.ci_low:.1f}-{o.ci_high:.1f})')
    ax.set_xticks(range(5),ticks,fontsize=9);ax.set_title(title);ax.grid(axis='y',alpha=.2);ax.set_axisbelow(True);ax.spines[['top','right']].set_visible(False);ax.margins(y=.25);ax.legend(loc='upper left',frameon=False)
axes[0].set_ylabel('Citizen calls per 100 property-years');fig.suptitle('Guests per bedroom: Airbnbs vs. non-rental homes with the same number of bedrooms',fontsize=14)
fig.text(.5,.01,'Counts: Airbnbs at or under / over the line. x = over-the-line Airbnbs vs. same-bedroom homes, with 95% interval. 1 and 5 bedrooms have too few to show alone but are in All.\nBedrooms from 2025 county tax records. 2016-09-27 to 2026-10-16. Homes sharing an address (mostly condos) left out. Associations, not proof of cause.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.055,1,.98))
for e in ['png','svg']:fig.savefig(OUT/f'guests_per_bedroom.{e}',dpi=160)
plt.close(fig);print(r.round(2).drop(columns=['airbnb_low','airbnb_high']).to_string())
