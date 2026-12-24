"""Exploratory direct and touching-neighbor category comparisons for saved study period."""
from pathlib import Path
import sys
from collections import Counter
import sys,json
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(ROOT));from processing.extended_period import load;x=load(measurable_only=True); years=x['summary']['exposure_years']
norm=lambda v:str(v).replace(' ','')
parcels={norm(f['properties']['pin']):f['properties'] for f in x['parcels']['features']}
calls=[c for c in x['calls'] if str(c['initiation']).casefold()=='cit initiated' and norm(c['pin']) in parcels]
categories=sorted({c['category'] for c in calls}); counts=Counter((norm(c['pin']),c['category']) for c in calls)
verified=pd.read_csv(ROOT/'processed_data/listing_matches/verified_listing_matches.csv',dtype={'matched_pin':str},low_memory=False)
verified['pin']=verified.matched_pin.map(norm);verified['current_guests']=pd.to_numeric(verified.current_guests,errors='coerce')
cap=verified.groupby('pin').current_guests.max(); licensed={k for k,p in parcels.items() if p['licensed']}; matched=set(cap.index)&set(parcels)
# The verified match audit includes two parcels marked nonlicensed in the
# older map snapshot. Keep them in the matched cohort and out of controls.
known_rentals=licensed|matched; controls=set(parcels)-known_rentals
cohorts={'all_licensed':licensed,'airbnb_matched':matched,'airbnb_6plus':matched & set(cap[cap>=6].index),'airbnb_8plus':matched & set(cap[cap>=8].index),'nonlicensed_homes':controls,'nonlicensed_no_licensed_neighbor':{k for k in controls if not any(norm(z) in known_rentals for z in parcels[k]['neighbor_pins'])}}
rows=[]
for group,pins in cohorts.items():
 for scope in ['direct','neighbor_only','combined']:
  for category in categories:
   memberships=[];denom=0
   for pin in pins:
    neighbors=[norm(z) for z in parcels[pin]['neighbor_pins'] if norm(z) in parcels]
    targets=([pin] if scope=='direct' else neighbors if scope=='neighbor_only' else [pin]+neighbors)
    denom+=len(targets); memberships.extend((target,category) for target in targets)
   events=sum(counts[t] for t in memberships); unique=sum(counts[t] for t in set(memberships)); rate=events/(denom*years) if denom else np.nan
   rows.append(dict(cohort=group,scope=scope,category=category,focal_parcels=len(pins),parcel_memberships=denom,call_memberships=events,distinct_parcel_calls=unique,years=years,rate_per_100_parcel_years=rate*100))
df=pd.DataFrame(rows); df.to_csv(OUT/'category_comparisons.csv',index=False)
base=df[df.cohort.eq('nonlicensed_homes')][['scope','category','rate_per_100_parcel_years']].rename(columns={'rate_per_100_parcel_years':'comparison_rate'})
r=df.merge(base,on=['scope','category']);r['difference_per_100']=r.rate_per_100_parcel_years-r.comparison_rate;r['rate_ratio']=r.rate_per_100_parcel_years/r.comparison_rate;r.to_csv(OUT/'category_differences.csv',index=False)
for scope in ['direct','neighbor_only']:
 part=r[(r.cohort=='airbnb_6plus')&(r.scope==scope)].sort_values('difference_per_100')
 fig,ax=plt.subplots(figsize=(10,9)); y=np.arange(len(part));ax.barh(y-.18,part.rate_per_100_parcel_years,height=.36,color='#2563eb',label='Airbnb matched, 6+ guests');ax.barh(y+.18,part.comparison_rate,height=.36,color='#b4becb',label='Homes without listed STVR license');ax.set_yticks(y,part.category);ax.invert_yaxis();ax.set_xlabel('Citizen-initiated calls per 100 parcel-years');ax.set_title(('On the focal properties' if scope=='direct' else 'On directly bordering residential parcels')+' | 2016-2026, exploratory');ax.grid(axis='x',alpha=.2);ax.legend();fig.tight_layout();fig.savefig(OUT/(scope+'_all_categories.png'),dpi=170);plt.close(fig)
noise=df[(df.scope=='direct') & (df.category=='Noise / loud parties')].set_index('cohort')
groups=[('Homes without a listed license','nonlicensed_homes'),('All licensed parcels','all_licensed'),('Airbnb-matched parcels','airbnb_matched'),('Airbnb, 6+ advertised guests','airbnb_6plus'),('Airbnb, 8+ advertised guests','airbnb_8plus')]
fig,ax=plt.subplots(figsize=(10,5)); y=np.arange(len(groups));ax.barh(y,[noise.loc[key,'rate_per_100_parcel_years'] for _,key in groups],color=['#9caaba','#b8c5d4','#7fa4df','#4d81d2','#255bb7']);ax.set_yticks(y,[name for name,_ in groups]);ax.invert_yaxis();ax.set_xlabel('Citizen-initiated noise / loud-party calls per 100 parcel-years');ax.set_title('Direct calls and advertised guest capacity | 2016-2026, exploratory');ax.grid(axis='x',alpha=.2)
for i,(_,key) in enumerate(groups):
 row=noise.loc[key];ax.text(row.rate_per_100_parcel_years+.1,i,f"{int(row.call_memberships)} calls; {int(row.focal_parcels)} parcels",va='center',fontsize=9)
ax.set_xlim(0,noise.loc[[key for _,key in groups],'rate_per_100_parcel_years'].max()*1.55);fig.tight_layout();fig.savefig(OUT/'noise_by_rental_group.png',dpi=170);plt.close(fig)
(OUT/'README.md').write_text('''# Exploratory call-category comparisons\n\nRun `python selected_plots_2016_2026/exploratory_call_comparisons/analyze.py` from the study root.\n\nSource: `data.js` and verified listing matches. Citizen-initiated recorded calls, 2016-09-27 through 2026-10-16; calendar-year rates, no occupancy adjustment. Only the 15 nuisance and crime categories covered in every year are used. Current licenses and listings are applied to all years, so early years include time before some homes were rentals. The 6+ and 8+ groups use maximum current advertised guest capacity among verified listings on each licensed parcel. The two verified matched parcels not marked licensed in the older map snapshot are included in the matched group and excluded from the comparison group; the all-licensed group uses the older snapshot.\n\nDirect rates use focal parcels. Neighbor-only rates use residential border-neighbor parcel memberships; combined uses focal plus neighbor memberships. Neighbors and calls may appear for multiple focal properties and the comparison groups may overlap. Distinct parcel calls are supplied as an audit; these rates are descriptive, not independent samples or causal estimates. The comparison group is residential parcels without a listed license, not necessarily owner-occupied. Airbnbs may be present among unlicensed parcels. Groups overlap: 8+ is a subset of 6+, and both are subsets of Airbnb-matched properties. Category selection is exploratory and must not be presented as confirmatory testing.\n''',encoding='utf8')
print('Cohorts:',{k:len(v) for k,v in cohorts.items()});print('Saved',len(df),'rows')
