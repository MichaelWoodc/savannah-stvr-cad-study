"""Calendar-year call-rate curves by capacity and permit occupancy type."""
from pathlib import Path
import sys
from collections import Counter,defaultdict
import sys,json,re
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2]; OUT=Path(__file__).resolve().parent
norm=lambda v:str(v).replace(' ','')
sys.path.insert(0,str(ROOT));from processing.extended_period import load;data=load(measurable_only=True);years=data['summary']['exposure_years']
parcels={norm(f['properties']['pin']):f['properties'] for f in data['parcels']['features']}
calls=[c for c in data['calls'] if str(c['initiation']).casefold()=='cit initiated' and norm(c['pin']) in parcels]; categories=sorted({c['category'] for c in calls});counts=Counter((norm(c['pin']),c['category']) for c in calls)
licenses=pd.read_csv(ROOT/'processed_data/licenses/licenses_normalized.csv',dtype=str).fillna('');licenses['permit_key']=licenses['Permit Number'].str.strip().str.upper(); metadata=licenses.set_index('permit_key')
old=[r for r in data['licenses'] if r['study_status']=='eligible_in_study' and norm(r['parcel_pin']) in parcels]
by_pin=defaultdict(list)
for row in old:
 key=row['permit_number'].strip().upper()
 if key not in metadata.index: continue
 record=metadata.loc[key];typ=str(record['Owner Occupied vs Non-Owner Occupied']).casefold();ptype='owner' if 'type 1:' in typ else 'non_owner' if 'type 2:' in typ else 'unknown';value=pd.to_numeric(record['Max. occupancy'],errors='coerce')
 by_pin[norm(row['parcel_pin'])].append((key,ptype,value))
verified=pd.read_csv(ROOT/'processed_data/listing_matches/verified_listing_matches.csv',dtype=str).fillna('');verified['pin']=verified.matched_pin.map(norm);verified['capacity']=pd.to_numeric(verified.current_guests,errors='coerce');advertised=verified.groupby('pin').capacity.max()
# Resolve two audited, source-supported matched parcels absent from the old map inventory.
for row in verified.itertuples():
 if row.pin in by_pin or row.pin not in parcels: continue
 for key in re.findall(r'SVR-\d+',row.matched_permits,flags=re.I):
  key=key.upper()
  if key in metadata.index:
   rec=metadata.loc[key];typ=str(rec['Owner Occupied vs Non-Owner Occupied']).casefold();ptype='owner' if 'type 1:' in typ else 'non_owner' if 'type 2:' in typ else 'unknown';by_pin[row.pin].append((key,ptype,pd.to_numeric(rec['Max. occupancy'],errors='coerce')))
parcel_rows=[]
for pin,permits in by_pin.items():
 types={t for _,t,_ in permits}; typ=next(iter(types)) if len(types)==1 else 'mixed';values=[v for _,_,v in permits]; licensed=float(sum(values)) if values and all(pd.notna(v) for v in values) else np.nan
 parcel_rows.append({'pin':pin,'permit_type':typ,'permit_count':len(permits),'licensed_capacity_total':licensed,'advertised_capacity':advertised.get(pin,np.nan),'old_map_licensed':bool(parcels[pin]['licensed'])})
frame=pd.DataFrame(parcel_rows); frame.to_csv(OUT/'parcel_capacity_cohorts.csv',index=False)
known={norm(p) for p in advertised.index}|{pin for pin,p in parcels.items() if p['licensed']};controls={pin for pin in parcels if pin not in known}
def metrics(pins,scope,category):
 targets=[]
 for pin in pins:
  neighbors=[norm(z) for z in parcels[pin]['neighbor_pins'] if norm(z) in parcels]
  targets.extend([pin] if scope=='direct' else neighbors if scope=='neighbor_only' else [pin]+neighbors)
 n=len(targets);n_calls=sum(counts[(pin,category)] for pin in targets);distinct=sum(counts[(pin,category)] for pin in set(targets))
 return n,n_calls,distinct,n_calls/(n*years)*100 if n else np.nan
rows=[]
PLOT_MAX=14 # plots stop at 14+; that point still includes larger homes, and the CSV keeps 15+ and 16+
cohorts={'advertised_airbnb_matched':frame[frame.advertised_capacity.notna()], 'licensed_all':frame[frame.old_map_licensed & frame.licensed_capacity_total.notna()], 'licensed_airbnb_matched':frame[frame.advertised_capacity.notna() & frame.licensed_capacity_total.notna()], 'licensed_single_permit':frame[frame.old_map_licensed & frame.licensed_capacity_total.notna() & frame.permit_count.eq(1)]}
for scope in ['direct','neighbor_only','combined']:
 for category in categories:
  base_n,base_calls,base_unique,baseline=metrics(controls,scope,category)
  for name,subset in cohorts.items():
   col='advertised_capacity' if name=='advertised_airbnb_matched' else 'licensed_capacity_total'
   for typ in ['owner','non_owner','mixed','unknown']:
    group=subset[subset.permit_type.eq(typ)]
    for minimum in range(2,17):
     part=group[group[col].ge(minimum)];n,events,unique,rate=metrics(part.pin,scope,category)
     rows.append(dict(capacity_type=name,scope=scope,category=category,permit_type=typ,minimum_capacity=minimum,focal_parcels=len(part),parcel_memberships=n,call_memberships=events,distinct_parcel_calls=unique,rate_per_100_parcel_years=rate,baseline_rate_per_100=baseline,baseline_focal_parcels=len(controls),baseline_parcel_memberships=base_n,baseline_call_memberships=base_calls))
results=pd.DataFrame(rows);results.to_csv(OUT/'capacity_threshold_curves.csv',index=False)
for category,slug in [('Noise / loud parties','noise_loud_party'),('Suspicious activity / person / vehicle','suspicious_activity')]:
 for scope in ['direct','neighbor_only','combined']:
  for capacity in ['advertised_airbnb_matched','licensed_all','licensed_airbnb_matched','licensed_single_permit']:
   d=results[(results.category==category)&(results.scope==scope)&(results.capacity_type==capacity)];fig,ax=plt.subplots(figsize=(11,6.5)); ax.axhline(d.baseline_rate_per_100.iloc[0],color='#5b6473',ls='--',label=f"Homes without listed STVR license: {d.baseline_rate_per_100.iloc[0]:.2f}")
   for typ,label,color in [('owner','Owner-occupied permit','#2263b9'),('non_owner','Non-owner-occupied permit','#d6751a')]:
    g=d[d.permit_type.eq(typ)&d.focal_parcels.ge(10)&d.minimum_capacity.le(PLOT_MAX)];ax.plot(g.minimum_capacity,g.rate_per_100_parcel_years,'o-',label=label,color=color)
    for r in g.itertuples():ax.annotate(f'n={r.focal_parcels}',(r.minimum_capacity,r.rate_per_100_parcel_years),xytext=(0,6),textcoords='offset points',ha='center',fontsize=7,color=color)
   titles={'advertised_airbnb_matched':'Advertised guest capacity: Airbnb-matched','licensed_all':'Total licensed capacity: all licensed parcels','licensed_airbnb_matched':'Total licensed capacity: Airbnb-matched parcels','licensed_single_permit':'Licensed capacity: single-permit parcels'}
   scope_title={'direct':'Direct calls at focal property','neighbor_only':'Calls at residential border neighbors','combined':'Calls at focal property and residential border neighbors'}[scope]
   ax.set(title=f'{category} | {titles[capacity]}\n'+scope_title,xlabel='Minimum guest capacity (overlapping thresholds)',ylabel='Calls per 100 parcel-membership years' if scope=='combined' else 'Calls per 100 parcel-years',ylim=(0,None));ax.margins(y=.18);ax.set_xticks(range(2,PLOT_MAX+1));ax.grid(alpha=.2);ax.legend(fontsize=9);fig.text(.5,.01,'2016-09-27 to 2026-10-16. Calendar years, no occupancy adjustment. Points with fewer than 10 focal parcels omitted. Exploratory.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.04,1,1));fig.savefig(OUT/f'{slug}_{scope}_{capacity}.png',dpi=160);fig.savefig(OUT/f'{slug}_{scope}_{capacity}.svg');plt.close(fig)
(OUT/'README.md').write_text('''# Capacity, permit occupancy type and calls\n\nRun `python selected_plots_2016_2026/capacity_by_occupancy/analyze.py` from the study root.\n\nRates are citizen-initiated calls per 100 calendar parcel-years for 2016-09-27 through 2026-10-16, with no occupancy adjustment. Only the 15 nuisance and crime categories covered in every year are used. Current licenses and listings are applied to all years, so early years include time before some homes were rentals. Baselines use residential parcels with no listed license or verified listing, and use the same direct, neighbor-only, or combined scope as the plotted series.\n\nEach point is a minimum capacity: for instance, 8+ includes properties at 10+. Threshold groups overlap and lines are descriptive. Plots stop at 14+, which still includes homes for 15 or more, and omit points with fewer than 10 focal parcels; the CSV retains all points. Owner and non-owner refer to certificate type, not independently verified occupancy. Parcels with mixed or unknown permit types are excluded from the plotted lines but retained in the CSV.\n\nAdvertised capacity is the maximum current guest count among verified Airbnb listings on a parcel and is available only for the matched cohort. Licensed capacity is the sum of known maximum occupancies across the parcel's eligible permits, and thus may represent multiple rental units; missing capacity causes exclusion. A single-permit sensitivity set is supplied. The full licensed cohort uses the older 991-parcel map inventory; five parcels lack matching current normalized permits and are excluded. The Airbnb matched set includes two verified parcels not marked licensed in that snapshot. Permit classifications and capacities come from the normalized license file joined by permit number, so current certificate attributes need not describe the entire call period.\n\nCombined rates divide calls at each focal parcel and its residential border neighbors by the total focal-plus-neighbor parcel memberships and calendar years; the baseline uses the same calculation around comparison homes. Neighbor rates use residential border-neighbor parcel memberships. Neighboring parcels and calls can repeat across focal properties; calls at a neighbor are not established to have been caused by a rental. None of these curves are causal or statistically adjusted.\n''',encoding='utf8')
print('Parcel types:',frame.groupby(['old_map_licensed','permit_type']).size().to_dict());print('Cohorts:',{k:len(v) for k,v in cohorts.items()},'baseline',len(controls));print('Generated',len(results),'rows')
