"""Party-house calls (noise, disturbance/nuisance, fights) by guest capacity, with parking shown separately."""
from collections import Counter
from pathlib import Path
import json,sys
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[2];OUT=Path(__file__).resolve().parent;sys.path.insert(0,str(ROOT))
from processing.extended_period import load
norm=lambda v:str(v).replace(' ','')
PLOT_MAX=14;MIN_RENTALS=10
CORE=['Noise / loud parties','Disturbance / nuisance','Fights / physical disturbances']
x=load(measurable_only=True);parcels={norm(f['properties']['pin']):f['properties'] for f in x['parcels']['features']}
cov=json.loads((ROOT/'processed_data/full_period_calls/coverage.json').read_text())
raw=pd.read_csv(ROOT/'processed_data/full_period_calls/combined_calls.csv',dtype=str).fillna('');raw=raw[raw.initiation.eq('Cit Initiated')];raw['pin']=raw.pin.map(norm)
core=raw[raw.category.isin(CORE)&~raw.type.str.contains('BARKING DOG')]
parking=raw[raw.type.str.contains('PARKING COMPLAINT')]
assert parking.date.between(cov['parking_date_start'],cov['parking_date_end']).all()
SETS={'party':(core,cov['exposure_years']),'parking':(parking,cov['parking_exposure_years'])}
frame=pd.read_csv(ROOT/'selected_plots_2016_2026/capacity_by_occupancy/parcel_capacity_cohorts.csv',dtype={'pin':str})
matched=set(frame[frame.advertised_capacity.notna()].pin);homes=[p for p,q in parcels.items() if not q['licensed'] and p not in matched]
near={p:[norm(z) for z in q['neighbor_pins'] if norm(z) in parcels] for p,q in parcels.items()}
rows=[]
for scope in ['direct','combined']:
    targets=lambda pins:[t for p in pins for t in ([p] if scope=='direct' else [p]+near[p])]
    for name,(calls,years) in SETS.items():
        c=Counter(calls.pin)
        def rate(pins):
            t=targets(pins);n=sum(c[p] for p in t);return n,n/(len(t)*years)*100 if t else float('nan')
        _,base=rate(homes)
        for typ in ['owner','non_owner']:
            for m in range(2,17):
                pins=list(frame[frame.permit_type.eq(typ)&frame.advertised_capacity.ge(m)].pin);n,r=rate(pins)
                top=sorted((sum(c[t] for t in targets([p])) for p in pins),reverse=True)
                rows.append(dict(scope=scope,calls_set=name,permit_type=typ,minimum_guests=m,rentals=len(pins),calls=n,rate_per_100=r,homes_rate_per_100=base,calls_at_two_busiest=sum(top[:2])))
r=pd.DataFrame(rows);r.to_csv(OUT/'party_house_calls.csv',index=False)
core.groupby(['category','type']).size().rename('calls_in_study').reset_index().to_csv(OUT/'call_types_used.csv',index=False)
for scope,title in [('direct','Calls at the rental itself'),('combined','Calls at the rental and bordering homes')]:
    fig,axes=plt.subplots(1,2,figsize=(16,6.5),gridspec_kw=dict(width_ratios=[1.6,1]))
    for ax,name,head in [(axes[0],'party','Noise, loud party, disturbance, nuisance and fights\nSept 27, 2016 to Oct 16, 2026'),(axes[1],'parking','Parking complaints\nJan 1 to Sept 20, 2024 only')]:
        d=r[r.scope.eq(scope)&r.calls_set.eq(name)];ax.axhline(d.homes_rate_per_100.iloc[0],ls='--',color='#5b6473',label=f'Homes without a rental license: {d.homes_rate_per_100.iloc[0]:.1f}')
        for typ,label,color,off in [('owner','Owner-occupied permit','#2263b9',-15),('non_owner','Non-owner-occupied permit','#d6751a',7)]:
            g=d[d.permit_type.eq(typ)&d.rentals.ge(MIN_RENTALS)&d.minimum_guests.le(PLOT_MAX)];ax.plot(g.minimum_guests,g.rate_per_100,'o-',color=color,label=label)
            for t in g.itertuples():ax.annotate(f'n={t.rentals}' if name=='party' else f'{t.calls}',(t.minimum_guests,t.rate_per_100),xytext=(0,off),textcoords='offset points',ha='center',fontsize=8,color=color)
        ax.set(title=head,xlabel='Minimum advertised guests (overlapping thresholds)',ylim=(0,None));ax.margins(y=.18);ax.set_xticks(range(2,PLOT_MAX+1));ax.grid(alpha=.2);ax.legend(fontsize=9,loc='upper left')
        ax.set_ylim(0,ax.get_ylim()[1]*1.12)
    axes[0].set_ylabel('Citizen calls per 100 parcel-years')
    fig.suptitle(f'Party-house calls by guest capacity | {title}',fontsize=14)
    fig.text(.5,.01,'Left labels: rentals in group. Right labels: number of parking calls. 14+ includes larger homes. Associations, not proof of cause.',ha='center',fontsize=9)
    fig.tight_layout(rect=(0,.035,1,.98))
    for e in ['png','svg']:fig.savefig(OUT/f'party_house_calls_{scope}.{e}',dpi=160)
    plt.close(fig)
(OUT/'README.md').write_text('''# Party-house calls by guest capacity

Run `python selected_plots_2016_2026/party_house_calls/analyze.py` from the study root, after `capacity_by_occupancy/analyze.py`.

Main panel: noise and loud-party, disturbance / nuisance, and fight calls (exact labels in `call_types_used.csv`). Barking dogs, trespass, vandalism, theft and domestic calls are not included. Fight labels mostly start in October 2023.

Parking has its own panel and scale because matched parking calls exist only for January 1 to September 20, 2024. The cleaned older police files do not contain parking complaints.
''',encoding='utf-8')
print(r[r.minimum_guests.isin([2,4,6,8,10,12,14])].round(1).to_string(index=False))
