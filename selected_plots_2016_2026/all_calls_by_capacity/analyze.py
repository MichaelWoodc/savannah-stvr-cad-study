"""Rebuild the older smooth capacity curve (all calls, rental + bordering homes) on current data."""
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
norm=lambda v:str(v).replace(' ','')
OCCUPANCY=.59;PLOT_MAX=14
v=pd.read_csv(ROOT/'processed_data/listing_matches/verified_listing_matches.csv',dtype=str);v['guests']=pd.to_numeric(v.current_guests,errors='coerce');v['pin']=v.matched_pin.map(norm)
cohorts={'current':v,'original_758':v[v.match_basis.eq('source_text_validated')]}
rows=[]
for window,start in [('2016-2026',None),('2024-09-21 on','2024-09-21')]:
    x=load(start,measurable_only=True);years=x['summary']['exposure_years'];parcels={norm(f['properties']['pin']):f['properties'] for f in x['parcels']['features']}
    near={p:[norm(z) for z in q['neighbor_pins'] if norm(z) in parcels] for p,q in parcels.items()}
    for outcome in ['All calls','Noise / loud parties']:
        c=Counter(norm(r['pin']) for r in x['calls'] if outcome=='All calls' or r['category']==outcome)
        for name,q in cohorts.items():
            g=q.groupby('pin').guests.max().dropna()
            for m in range(2,17):
                pins=[p for p in g[g>=m].index if p in parcels];d=sum(c[p] for p in pins);n=sum(c[z] for p in pins for z in near[p]);k=sum(len(near[p]) for p in pins)
                rows.append(dict(window=window,outcome=outcome,cohort=name,minimum_guests=m,rentals=len(pins),direct_calls=d,neighbor_calls=n,neighbors_per_rental=k/len(pins),
                    per_rental_occupied_year=(d+n)/len(pins)/years/OCCUPANCY,direct_per_occupied_year=d/len(pins)/years/OCCUPANCY,per_100_parcel_years=(d+n)/(len(pins)+k)/years*100))
r=pd.DataFrame(rows);r.to_csv(OUT/'all_calls_by_capacity.csv',index=False)
d=r[r.outcome.eq('All calls')&r.cohort.eq('current')&r.minimum_guests.le(PLOT_MAX)]
fig,ax=plt.subplots(figsize=(11,6.5))
for w,color,label in [('2016-2026','#2563eb','2016-09-27 to 2026-10-16'),('2024-09-21 on','#94a3b8','2024-09-21 to 2026-10-16 (period of the older plot)')]:
    q=d[d.window.eq(w)];ax.plot(q.minimum_guests,q.per_rental_occupied_year,'o-',color=color,label=label)
    if w=='2016-2026':
        for t in q.itertuples():ax.annotate(f'n={t.rentals}',(t.minimum_guests,t.per_rental_occupied_year),xytext=(0,8),textcoords='offset points',ha='center',fontsize=8)
ax.set(title='All nuisance and crime calls by advertised guest capacity\nCalls at the rental plus its bordering homes',xlabel='Minimum advertised guest capacity (overlapping thresholds)',ylabel='Citizen calls per rental, per estimated occupied year',ylim=(0,None));ax.margins(y=.12);ax.set_xticks(range(2,PLOT_MAX+1));ax.grid(alpha=.2);ax.legend(loc='upper left')
fig.text(.5,.01,'59% occupancy scenario. Not divided by the number of bordering homes. 14+ includes larger homes. Associations, not proof of cause.',ha='center',fontsize=9);fig.tight_layout(rect=(0,.035,1,1))
for e in ['png','svg']:fig.savefig(OUT/f'all_calls_by_capacity.{e}',dpi=160)
(OUT/'README.md').write_text('''# All calls by guest capacity

Run `python selected_plots_2016_2026/all_calls_by_capacity/analyze.py` from the study root.

Follows the stated definition of the older `capacity_vs_citizen_calls.png`: all citizen calls at each rental plus its residential border neighbors, per rental, per occupied year at 59% occupancy. The older image's exact script and data were never found, so this is a rebuild by definition, not an exact reproduction. Parking is excluded. Calls can repeat across neighboring rentals. The CSV also has rates divided by the number of parcels, rental-only rates, noise calls, and the original 758 listings.
''',encoding='utf-8')
