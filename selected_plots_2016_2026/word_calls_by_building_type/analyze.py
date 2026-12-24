"""Listing words and noise calls, separately for houses and duplexes, townhouses, and condos and apartments."""
from pathlib import Path
import json,warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator,FuncFormatter,NullFormatter
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent;WORDS=OUT.parent/'word_call_associations'
norm=lambda v:str(v).replace(' ','')
frame=pd.read_csv(WORDS/'parcel_word_call_inputs.csv',dtype={'pin':str});frame['pin']=frame.pin.map(norm)
labels=pd.read_csv(WORDS/'all_word_association_results.csv').drop_duplicates('feature').set_index('feature').label
a=pd.read_csv(ROOT/'raw_data/registvr_neighborhood_assessor.csv',dtype=str).fillna('').set_index('pin')
def kind(pin):
    if pin not in a.index:return 'unknown'
    cards=[{r[0]:r[1] for r in s['table_rows'] if len(r)>1} for s in json.loads(a.residential_building_sections[pin] or '[]')]
    types={c.get('Type','')[:1] for c in cards}-{''};styles=' '.join(c.get('Style/Stories','') for c in cards)
    if a.property_class[pin].startswith('35') or '2' in types:return 'apartment'   # county codes 352 and 3521, or "Low Rise Multiple"
    if types=={'1'}:return 'free_standing'
    if types and types<={'1','5'}:return 'duplex'                                  # county type "Multi-Family", one residential parcel
    if types=={'3'}:return 'flat' if any(s in styles for s in ['19 -','20 -']) else 'townhouse'
    return 'unknown'
frame['building']=frame.pin.map(kind)
frame[['pin','building','direct_noise_calls']].to_csv(OUT/'building_types.csv',index=False)
print(frame.groupby('building').agg(n=('pin','size'),calls=('direct_noise_calls','sum')).to_string())
GROUPS={'houses_and_duplexes':(['free_standing','duplex'],'Free-standing houses and duplexes'),'free_standing_only':(['free_standing'],'Free-standing houses only'),
    'townhouses':(['townhouse'],'Townhouses and row houses'),'houses_duplexes_townhouses':(['free_standing','duplex','townhouse'],'Houses, duplexes and townhouses'),'condos_and_apartments':(['flat','apartment'],'Condo flats and small apartment buildings')}
def fit(part,feature):
    y=part.direct_noise_calls.astype(float);on=part[feature].fillna(0).eq(1)
    if min(on.sum(),(~on).sum())<10 or min(y[on].sum(),y[~on].sum())<3 or y.sum()<20:return None
    X=pd.DataFrame(dict(c=1.,feature=on*1.,guests=np.log1p(part.advertised_guests),licenses=np.log1p(part.license_count),owner=part.permit_type.eq('owner')*1.))
    X=X.loc[:,[k for k in X if k=='c' or X[k].nunique()>1]]
    with warnings.catch_warnings():
        warnings.simplefilter('ignore');m=sm.GLM(y,X,family=sm.families.Poisson(),offset=np.log(part.direct_calendar_parcel_years)).fit(cov_type='cluster',cov_kwds={'groups':pd.factorize(part.cluster)[0]},maxiter=100)
    b,s=m.params['feature'],m.bse['feature']
    return (b,s,m.pvalues['feature']) if m.converged and np.isfinite(b+s) and s<=2.5 else None
rows=[]
for name,(kinds,_) in GROUPS.items():
    part=frame[frame.building.isin(kinds)];calm=part.drop(part.direct_noise_calls.nlargest(5).index)
    for f,label in labels.items():
        on=part[f].fillna(0).eq(1);r=dict(group=name,feature=f,label=label,homes=len(part),with_word=int(on.sum()),calls_with=int(part.direct_noise_calls[on].sum()),calls_without=int(part.direct_noise_calls[~on].sum()))
        e=fit(part,f)
        if e:
            r.update(ratio=np.exp(e[0]),ci_low=np.exp(e[0]-1.96*e[1]),ci_high=np.exp(e[0]+1.96*e[1]),p=e[2]);t=fit(calm,f);r['ratio_without_five_busiest']=np.exp(t[0]) if t else np.nan
        rows.append(r)
r=pd.DataFrame(rows)
for g,i in r[r.p.notna()].groupby('group').groups.items():r.loc[i,'q']=multipletests(r.p[i],method='fdr_bh')[1]
r.to_csv(OUT/'results.csv',index=False)
for name,(_,title) in GROUPS.items():
    d=r[r.group.eq(name)&r.ratio.notna()].sort_values('ratio')
    if d.empty:print('no estimates',name);continue
    fig,ax=plt.subplots(figsize=(12,max(4,2.4+len(d)*.42)));i=np.arange(len(d))
    ax.errorbar(d.ratio,i,xerr=[d.ratio-d.ci_low,d.ci_high-d.ratio],fmt='o',capsize=3,color='#2563eb',label='Rate ratio and 95% interval');ax.axvline(1,color='#63758b',ls='--',label='No association: ratio = 1')
    ax.set_yticks(i,[f'{t.label}  [n={t.with_word}; q={t.q:.3f}]' for t in d.itertuples()]);ax.set_xscale('log');ax.grid(axis='x',alpha=.2)
    lo,hi=ax.get_xlim();ax.xaxis.set_major_locator(FixedLocator([v for v in (.05,.1,.25,.5,1,2,3,5,10,20,50) if lo<=v<=hi]));ax.xaxis.set_major_formatter(FuncFormatter(lambda v,_:f'{v:g}'));ax.xaxis.set_minor_formatter(NullFormatter())
    n=int(d.homes.iloc[0]);calls=int(d.calls_with.iloc[0]+d.calls_without.iloc[0])
    ax.set(title=f'Listing words and noise / loud-party calls | {title}\n{n} Airbnbs, {calls} calls at the property | adjusted for guests, license count, permit type',xlabel='Adjusted call-rate ratio (log scale)');ax.legend(fontsize=9,loc='lower right')
    fig.text(.5,.01,'2016-09-27 to 2026-10-16. n = Airbnbs with the word. q = corrected for testing many words; under 0.05 is clear. Associations, not proof of cause.',ha='center',fontsize=8);fig.tight_layout(rect=(0,.035,1,1))
    for e in ['png','svg']:fig.savefig(OUT/f'{name}.{e}',dpi=160)
    plt.close(fig)
print(r[r.ratio.notna()&r.group.ne('free_standing_only')].sort_values(['group','ratio'],ascending=[True,False])[['group','label','homes','with_word','calls_with','calls_without','ratio','ci_low','ci_high','q','ratio_without_five_busiest']].round(2).to_string())
