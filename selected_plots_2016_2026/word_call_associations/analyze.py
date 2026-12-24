"""Noise/loud-party word associations using the selected calendar-year cohort."""
from pathlib import Path
import sys
import sys,json,warnings
from collections import Counter
import numpy as np
import pandas as pd
import statsmodels.api as sm
from statsmodels.stats.multitest import multipletests
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.ticker import FixedLocator, FuncFormatter, NullFormatter
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
norm=lambda v:str(v).replace(' ','')
sys.path.insert(0,str(ROOT));from processing.extended_period import load;x=load(measurable_only=True);years=x['summary']['exposure_years']; parcels={norm(f['properties']['pin']):f['properties'] for f in x['parcels']['features']}
calls=[c for c in x['calls'] if c['initiation'].casefold()=='cit initiated' and c['category']=='Noise / loud parties' and norm(c['pin']) in parcels];counts=Counter(norm(c['pin']) for c in calls)
frame=pd.read_csv(ROOT/'adjusted_association_plots/property_feature_call_audit.csv',dtype={'pin':str});frame['parcel_key']=frame.pin.map(norm);frame=frame[frame.advertised_guests.notna() & frame.advertised_guests.gt(0) & frame.parcel_key.isin(parcels)].copy()
clusters=pd.read_csv(ROOT/'amenity_votes/validation_groups.csv',dtype={'pin':str});clusters['parcel_key']=clusters.pin.map(norm);cluster_map=clusters.set_index('parcel_key').validation_group;frame['cluster']=frame.parcel_key.map(cluster_map);assert frame.cluster.notna().all()
audit=pd.read_csv(ROOT/'adjusted_association_plots/all_adjusted_associations.csv');labels=audit[['feature','label']].drop_duplicates('feature').set_index('feature').label.to_dict()
# Include unsupported features in the audit even if prior plots never estimated them.
am=json.loads((ROOT/'amenity_votes/data.js').read_text(encoding='utf8').split('=',1)[1].rstrip(';\n '))
for f in am['features']:labels.setdefault('mention_'+f['id'],f['label'])
for key in ['bachelor','bachelorette','engagement','wedding']:labels.setdefault('keyword_'+key,key.title()+' events')
for event in ['bachelor','bachelorette','wedding']:
 mention,keyword='mention_'+event,'keyword_'+event
 frame[mention]=frame[[mention,keyword]].max(axis=1)
for key in ['keyword_pool_table','keyword_swimming_pool','keyword_hot_tub','keyword_jacuzzi','keyword_bachelor','keyword_bachelorette','keyword_wedding']:labels.pop(key,None)
labels['mention_hot_tub']='Hot tub / Jacuzzi';labels['mention_pool']='Swimming pool';labels['mention_pool_table']='Pool table / billiards'
features={k:v for k,v in labels.items() if k in frame.columns and (k.startswith('mention_') or k.startswith('keyword_'))}
for scope in ['direct','combined']:
 c=[];exposure=[]
 for pin in frame.parcel_key:
  neighbors=[norm(z) for z in parcels[pin]['neighbor_pins'] if norm(z) in parcels]
  targets=[pin] if scope=='direct' else [pin]+neighbors
  c.append(sum(counts[z] for z in targets));exposure.append(years*len(targets))
 frame[scope+'_noise_calls']=c;frame[scope+'_calendar_parcel_years']=exposure
frame.to_csv(OUT/'parcel_word_call_inputs.csv',index=False)
records=[]
for scope in ['direct','combined']:
 for cohort in ['all','owner','non_owner']:
  part=frame if cohort=='all' else frame[frame.permit_type.eq(cohort)]
  y=part[scope+'_noise_calls'].astype(float)
  for feature,label in features.items():
   present=part[feature].fillna(0).astype(float).eq(1)
   info={'scope':scope,'cohort':cohort,'feature':feature,'label':label,'properties':len(part),'present_properties':int(present.sum()),'absent_properties':int((~present).sum()),'present_call_memberships':int(y[present].sum()),'absent_call_memberships':int(y[~present].sum()),'adjusted_rate_ratio':np.nan,'ci_low':np.nan,'ci_high':np.nan,'p_value':np.nan,'status':'insufficient support'}
   if min(present.sum(),(~present).sum())>=10 and min(y[present].sum(),y[~present].sum())>=3 and y.sum()>=20:
    design=pd.DataFrame({'intercept':1.,'feature':present.astype(float),'log_advertised_guests':np.log1p(part.advertised_guests),'log_license_count':np.log1p(part.license_count)},index=part.index)
    if cohort=='all':design['owner']=part.permit_type.eq('owner').astype(float)
    try:
     with warnings.catch_warnings():
      warnings.simplefilter('ignore');fit=sm.GLM(y,design,family=sm.families.Poisson(),offset=np.log(part[scope+'_calendar_parcel_years'])).fit(cov_type='cluster',cov_kwds={'groups':part.cluster},maxiter=100)
     beta=float(fit.params['feature']);se=float(fit.bse['feature'])
     if not fit.converged or not np.isfinite(beta+se) or se>2.5:raise ValueError('unstable estimate')
     info.update(adjusted_rate_ratio=np.exp(beta),ci_low=np.exp(beta-1.96*se),ci_high=np.exp(beta+1.96*se),p_value=float(fit.pvalues['feature']),status='estimated')
    except Exception as e:info['status']=str(e)
   records.append(info)
r=pd.DataFrame(records);r['q_fdr_within_plot']=np.nan
for keys,part in r.groupby(['scope','cohort']):
 valid=part.p_value.notna()
 if valid.any():r.loc[part[valid].index,'q_fdr_within_plot']=multipletests(part.loc[valid,'p_value'],method='fdr_bh')[1]
r.to_csv(OUT/'all_word_association_results.csv',index=False)
for (scope,cohort),group in r.groupby(['scope','cohort']):
 part=group[group.status.eq('estimated')].sort_values('adjusted_rate_ratio'); group.to_csv(OUT/f'{scope}_{cohort}_data.csv',index=False)
 if part.empty:continue
 fig,ax=plt.subplots(figsize=(12,max(5,2.4+len(part)*.42))); yy=np.arange(len(part));v=part.adjusted_rate_ratio
 ax.errorbar(v,yy,xerr=[v-part.ci_low,part.ci_high-v],fmt='o',capsize=3,color='#2563eb',label='Rate ratio and 95% interval');ax.axvline(1,color='#63758b',ls='--',label='No association: ratio = 1')
 ax.set_yticks(yy,[f'{row.label}  [n={row.present_properties}; q={row.q_fdr_within_plot:.3f}]' for row in part.itertuples()]);ax.set_xscale('log');ax.grid(axis='x',alpha=.2)
 # Keep the logarithmic positions while displaying whole-number ratios.
 low,high=ax.get_xlim()
 ticks=[v for v in (0.5,1,2,3,4,5,6,7,8,9,10,20,50,100,200,500,1000) if low<=v<=high]
 ax.xaxis.set_major_locator(FixedLocator(ticks))
 ax.xaxis.set_major_formatter(FuncFormatter(lambda value, pos: f'{value:g}'))
 ax.xaxis.set_minor_formatter(NullFormatter())
 scope_title='Direct calls at property' if scope=='direct' else 'Calls at property + residential border neighbors';cohort_title={'all':'All matched permit types','owner':'Owner-occupied permits','non_owner':'Non-owner-occupied permits'}[cohort]
 ax.set(title=f'Noise / loud-party calls | {scope_title}\n{cohort_title} | controls: advertised guests, license count'+(', permit type' if cohort=='all' else ''),xlabel='Adjusted call-rate ratio (log scale)');ax.legend(fontsize=9);fig.text(.5,.01,'2016-09-27 to 2026-10-16. Calendar-year exposure; no occupancy adjustment. Exploratory associations, not causal effects.',ha='center',fontsize=8);fig.tight_layout(rect=(0,.035,1,1))
 for ext in ['png','svg']:fig.savefig(OUT/f'{scope}_{cohort}.{ext}',dpi=160)
 plt.close(fig)
(OUT/'README.md').write_text('''# Word associations with noise / loud-party calls\n\nRun `python selected_plots_2016_2026/word_call_associations/analyze.py` from the study root.\n\nMatches the selected plots: citizen-initiated calls in the `Noise / loud parties` category, 2016-09-27 to 2026-10-16, based on the 2016-2023 cleaned police files plus the existing 2024-2026 data, and verified Airbnb-matched parcels with known current advertised capacity. Direct means the property alone; combined includes the focal property and residential parcels sharing a border. Exposures are calendar parcel-years: there is no 59% occupancy adjustment. Calls and neighboring parcels may appear in multiple focal neighborhoods.\n\nEach word/amenity is fit separately using a Poisson model with a log exposure offset, controlling for log(1 + advertised guests) and log(1 + number of licenses); the all-permit group also controls for owner/non-owner permit type. Standard errors are clustered by the study validation groups. Error bars are 95% model intervals. Each q value is Benjamini-Hochberg adjusted across estimable features within that specific scope and cohort plot; the many plots and outcomes explored elsewhere are not covered by this correction. Rates and covariates are descriptive associations, not causal effects; models are exploratory, and the 95% intervals are not multiplicity-adjusted.\n\nListings use existing feature flags and case-insensitive keyword matching. Hot tub/Jacuzzi and swimming-pool duplicate indicators are merged; swimming pools and pool tables remain distinct. Bachelor, bachelorette, and wedding/bridal mention flags each combine the broader mention and stricter affirmative-event indicator; they do not assert every mention is an invitation. Sparse or unstable estimates are in the data CSV with their status, even when not shown in the plot. `parcel_word_call_inputs.csv` preserves the property-level inputs and existing source feature flags. Call counts in combined models are neighborhood memberships, not unique calls across the cohort.\n''',encoding='utf8')
print('Matched properties',len(frame),'calls',len(calls));print(r.groupby(['scope','cohort','status']).size().to_string())
