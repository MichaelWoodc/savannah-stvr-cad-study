"""Do listings that welcome (or prohibit) parties and events have more calls? Direct and neighbor-inclusive."""
from collections import Counter
from pathlib import Path
import re,sys,warnings
import numpy as np
import pandas as pd
import statsmodels.api as sm
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT))
from processing.extended_period import load,MEASURABLE
norm=lambda v:str(v).replace(' ','')
THRESHOLD=.8
GROUPS=[('welcomes','Markets events / gatherings','#c2410c'),('neutral','Says neither','#94a3b8'),('prohibits','Bans parties / limits noise','#1d6fb8')]
WINDOWS=[('2016-2026 (all years)',None,None),('2016-2021',None,'2021-12-31'),('2022-2026','2022-01-01',None),('2024-09-21 on (original map period)','2024-09-21',None)]
OUTCOMES={'Noise / loud parties':['Noise / loud parties'],'Noise, party and disturbance':['Noise / loud parties','Disturbance / nuisance'],'All nuisance and crime calls':None}

scores=pd.read_csv(ROOT/'party_sentiment/listing_scores.csv',dtype={'listing_id':str})
verified=pd.read_csv(ROOT/'processed_data/listing_matches/verified_listing_matches.csv',dtype=str)
scores['pin']=scores.listing_id.map(dict(zip(verified.listing_id,verified.matched_pin.map(norm))))
assert scores.pin.notna().all()
# A prohibition needs an actual rule sentence (either order: "no parties", "parties are not allowed"), not only a model score.
EVENT=r'(?:part(?:y|ies)\b(?! of)|events?\b|gatherings?\b|loud\b|noise\b|quiet hours)'
RULE=re.compile(r'\b(?:no|not|never|prohibited|forbidden|unable|don.t|cannot)\b[^.!?\n]{0,60}\b'+EVENT+'|'+EVENT+r'[^.!?\n]{0,60}\b(?:not allowed|not permitted|not tolerated|prohibited|forbidden|to a minimum)|\bquiet hours\b|\bnoise ordinance\b',re.I)
def description(listing_id):
    text=(ROOT/'amenity_word_bank/source_cache'/(listing_id+'.txt')).read_text(encoding='utf-8-sig');keep=[];section=''
    for line in text.splitlines():
        if line.startswith('==='):section=line.strip('= ').upper();continue
        if section in ('FULL DESCRIPTION','AMENITIES'):keep.append(line)
    return '\n'.join(keep)
scores['rule']=scores.listing_id.map(lambda i:bool(RULE.search(description(i))))
print('listings: model>=.8',int(scores.party_restriction.ge(THRESHOLD).sum()),'| rule text',int(scores.rule.sum()),'| both',int((scores.rule&scores.party_restriction.ge(THRESHOLD)).sum()))
scores['prohibits']=scores.rule&scores.party_restriction.ge(.5)
parcel=scores.groupby('pin').agg(welcome=('party_signal','max'),restrict=('prohibits','max'),listings=('listing_id','size'))
audit=pd.read_csv(ROOT/'adjusted_association_plots/property_feature_call_audit.csv',dtype={'pin':str});audit['pin']=audit.pin.map(norm)
clusters=pd.read_csv(ROOT/'amenity_votes/validation_groups.csv',dtype={'pin':str});audit['cluster']=audit.pin.map(dict(zip(clusters.pin.map(norm),clusters.validation_group)))
frame=audit[['pin','address','permit_type','license_count','advertised_guests','cluster']].merge(parcel,left_on='pin',right_index=True,how='inner')
frame=frame[frame.advertised_guests.gt(0)&frame.pin.isin(pd.read_csv(MEASURABLE,dtype=str).pin)].copy()
# A parcel with both kinds of text (often different units) counts as welcoming.
frame['group']=np.where(frame.welcome.ge(THRESHOLD),'welcomes',np.where(frame.restrict.astype(bool),'prohibits','neutral'))

rates=[];models=[]
for window,start,end in WINDOWS:
    x=load(start,end,measurable_only=True);years=x['summary']['exposure_years']
    parcels={norm(f['properties']['pin']):f['properties'] for f in x['parcels']['features']}
    home=[p for p,v in parcels.items() if not v['licensed'] and p not in parcel.index]
    near={p:[p]+[norm(z) for z in parcels[p]['neighbor_pins'] if norm(z) in parcels] for p in parcels}
    for outcome,cats in OUTCOMES.items():
        counts=Counter(norm(c['pin']) for c in x['calls'] if cats is None or c['category'] in cats)
        for scope in ['direct','combined']:
            targets=lambda p:[p] if scope=='direct' else near[p]
            base=sum(counts[t] for p in home for t in targets(p))/sum(len(targets(p)) for p in home)/years*100
            y=frame.pin.map(lambda p:sum(counts[t] for t in targets(p))).astype(float);exposure=frame.pin.map(lambda p:len(targets(p))*years).astype(float)
            for key,_,_ in GROUPS:
                m=frame.group.eq(key);rates.append(dict(window=window,outcome=outcome,scope=scope,group=key,parcels=int(m.sum()),calls=int(y[m].sum()),parcels_with_calls=int((y[m]>0).sum()),rate_per_100=y[m].sum()/exposure[m].sum()*100,homes_rate_per_100=base))
            design=pd.DataFrame(dict(intercept=1.,welcomes=frame.group.eq('welcomes')*1.,prohibits=frame.group.eq('prohibits')*1.,log_guests=np.log1p(frame.advertised_guests),log_licenses=np.log1p(frame.license_count),owner=frame.permit_type.eq('owner')*1.))
            with warnings.catch_warnings():
                warnings.simplefilter('ignore');fit=sm.GLM(y,design,family=sm.families.Poisson(),offset=np.log(exposure)).fit(cov_type='cluster',cov_kwds={'groups':frame.cluster},maxiter=100)
            for key in ['welcomes','prohibits']:
                b,se=fit.params[key],fit.bse[key];n=int(y[frame.group.eq(key)].sum())
                models.append(dict(window=window,outcome=outcome,scope=scope,group=key,calls=n,rate_ratio_vs_neutral=np.exp(b),ci_low=np.exp(b-1.96*se),ci_high=np.exp(b+1.96*se),p_value=fit.pvalues[key],supported=n>=5))
rates=pd.DataFrame(rates);models=pd.DataFrame(models)
rates.to_csv(OUT/'party_language_rates.csv',index=False);models.to_csv(OUT/'party_language_models.csv',index=False);frame.to_csv(OUT/'parcel_party_language.csv',index=False)

main=WINDOWS[0][0]
for scope,title in [('direct','Calls at the rental itself'),('combined','Calls at the rental and bordering homes')]:
    fig,axes=plt.subplots(1,3,figsize=(15,5.6))
    for ax,outcome in zip(axes,OUTCOMES):
        d=rates[rates.window.eq(main)&rates.outcome.eq(outcome)&rates.scope.eq(scope)].set_index('group')
        for i,(key,label,color) in enumerate(GROUPS):
            r=d.loc[key];ax.bar(i,r.rate_per_100,color=color,width=.65)
            ax.annotate(f'{r.rate_per_100:.1f}\n{int(r.parcels)} rentals, {int(r.calls)} calls',(i,r.rate_per_100),xytext=(0,4),textcoords='offset points',ha='center',fontsize=9)
        ax.axhline(d.homes_rate_per_100.iloc[0],ls='--',color='#475569',label=f'Homes without a rental license: {d.homes_rate_per_100.iloc[0]:.1f}')
        ax.set_xticks(range(3),['Markets events\n/ gatherings','Says neither','Bans parties\n/ limits noise']);ax.set_title(outcome);ax.set_ylim(0,max(d.rate_per_100.max(),d.homes_rate_per_100.iloc[0])*1.35);ax.grid(axis='y',alpha=.2);ax.legend(fontsize=8,loc='upper right')
    axes[0].set_ylabel('Citizen calls per 100 parcel-years')
    fig.suptitle(f'What the listing says about parties and events | {title}');fig.text(.5,.01,'2016-09-27 to 2026-10-16. Current listing text applied to all years. Unadjusted rates; associations, not proof of cause.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.035,1,.95))
    for ext in ['png','svg']:fig.savefig(OUT/f'party_language_rates_{scope}.{ext}',dpi=160)
    plt.close(fig)
    fig,axes=plt.subplots(1,3,figsize=(15,5.6),sharey=True)
    for ax,outcome in zip(axes,OUTCOMES):
        for j,(key,label,color) in enumerate([GROUPS[0],GROUPS[2]]):
            d=models[models.outcome.eq(outcome)&models.scope.eq(scope)&models.group.eq(key)].reset_index(drop=True);yy=np.arange(len(d))*1.+(-.13 if j==0 else .13);ok=d.supported
            ax.errorbar(d.rate_ratio_vs_neutral[ok],yy[ok],xerr=[(d.rate_ratio_vs_neutral-d.ci_low)[ok],(d.ci_high-d.rate_ratio_vs_neutral)[ok]],fmt='o',capsize=3,color=color,label=label)
        ax.axvline(1,ls='--',color='#64748b');ax.set_xscale('log');ax.set_xticks([.25,.5,1,2,4],['0.25','0.5','1','2','4']);ax.minorticks_off();ax.set_title(outcome);ax.set_yticks(range(len(WINDOWS)),[w for w,_,_ in WINDOWS]);ax.set_xlabel('Call rate vs. listings that say neither (1 = same)');ax.grid(axis='x',alpha=.2)
    axes[0].invert_yaxis();h,l=axes[2].get_legend_handles_labels();fig.legend(h,l,fontsize=9,ncol=2,loc='upper center',bbox_to_anchor=(.5,.945))
    fig.suptitle(f'Party / event language, adjusted for guest capacity, permit type and license count | {title}');fig.text(.5,.01,'Bars are 95% intervals. Points with fewer than 5 calls omitted. Exploratory associations, not proof of cause.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.035,1,.95))
    for ext in ['png','svg']:fig.savefig(OUT/f'party_language_adjusted_{scope}.{ext}',dpi=160)
    plt.close(fig)
(OUT/'README.md').write_text('''# Party and event language in listings vs. calls

Run `python selected_plots_2016_2026/party_language/analyze.py` from the study root, after `processing.expanded_associations`.

Groups come from the saved call-blind text model in `party_sentiment/` and its wording. "Markets events / gatherings" needs a score of 0.8 or more and a sentence that affirmatively markets events; most say things like "ideal for reunions or bridal parties", not "parties welcome". "Bans parties / limits noise" needs an explicit rule sentence and a score of 0.5 or more. A rental with both kinds of text counts as marketing events. Everything else is "says neither".

Calls are the 15 nuisance and crime categories covered in every year, 2016-09-27 to 2026-10-16. Listing text is current, so early years include time before some homes were rentals; the adjusted plot repeats the result in shorter windows for that reason. Neighbor-inclusive counts can repeat a call across nearby rentals. These are associations, not proof of cause.
''',encoding='utf-8')
print(rates[rates.window.eq(main)].round(2).to_string());print(models.round(3).to_string())
