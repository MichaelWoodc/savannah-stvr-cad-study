"""Match the cleaned 2016-2023 police files (cleaned_cfs/) to the fixed residential study parcels.

Same rule as the 2024 log: one unambiguous parcel address, and coordinates may not contradict it.
2024 onward keeps coming from the existing sources, so no call is counted twice.
Run: python -m processing.historical_calls
"""
from collections import defaultdict
from pathlib import Path
import json
import pandas as pd
from processing.cad_normalization import normalize_cad_address

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'processed_data/historical_calls'
CUTOFF='2024-01-01'

def read_cleaned(root=ROOT):
    frames=[];types={}
    for path in sorted((Path(root)/'cleaned_cfs').glob('*.xlsx')):
        book=pd.read_excel(path,sheet_name=['Calls','Key'],dtype={'Time':str,'Unit':str})
        frame=book['Calls'].copy();frame['source_file']=path.name;frame['source_row']=range(2,len(frame)+2)
        frames.append(frame)
        key=book['Key'].dropna(subset=['Call Type'])
        types.update(zip(key['Call Type'],key['Website category']))
    return pd.concat(frames,ignore_index=True),types

def address_index(root=ROOT):
    root=Path(root);addresses=defaultdict(set)
    digest=pd.read_csv(root/'neighborhood_occupancy_plots/digest_parcel_addresses.csv',dtype=str).fillna('')
    for r in digest.itertuples():
        key=normalize_cad_address(r.PropAddress_Full)['street_building_candidate_key']
        if key:addresses[key].add(r.parcel_key)
    licenses=pd.read_csv(root/'processed_data/licenses/licenses_normalized.csv',dtype=str).fillna('')
    for r in licenses.itertuples():
        if r.house_number and r.street_suffix:addresses[r.normalized_building_address].add(r.source_apn_key)
    return addresses

def parcel_index(root=ROOT):
    from shapely.geometry import shape
    from shapely.strtree import STRtree
    # The raw_data copy can be a Git LFS pointer; 1_parcels can hold the same full file locally.
    path=next(p for p in [Path(root)/'1_parcels/Parcel_Digest_2025.geojson',Path(root)/'raw_data/Parcel_Digest_2025.geojson'] if p.exists() and p.stat().st_size>1_000_000)
    geoms=[];pins=[]
    for f in json.loads(path.read_text(encoding='utf-8-sig'))['features']:
        if f['geometry']:
            g=shape(f['geometry'])
            if not g.is_empty:geoms.append(g);pins.append(str(f['properties']['PIN']).replace(' ','').upper())
    return STRtree(geoms),pins

def match(calls,root=ROOT):
    """Return calls with the assigned pin ('' when not definitively a study parcel) and the method."""
    from shapely import points
    canonical={p.replace(' ',''):p for p in pd.read_csv(Path(root)/'parcel_rates.csv',dtype=str,encoding='utf-8-sig').pin}
    addresses=address_index(root);tree,pins=parcel_index(root)
    keys={a:normalize_cad_address(a)['street_building_candidate_key'] for a in calls.Address.unique()}
    calls=calls.reset_index(drop=True).copy()
    candidates=[addresses.get(keys[a],set()) if keys[a] else set() for a in calls.Address]
    spatial=defaultdict(set)
    located=calls.index[calls.Lat.notna()&calls.Lon.notna()&pd.Series([len(c)==1 for c in candidates])]
    rows,geoms=tree.query(points(calls.Lon[located].to_numpy(float),calls.Lat[located].to_numpy(float)),predicate='intersects')
    for r,g in zip(rows,geoms):spatial[located[r]].add(pins[g])
    assigned=[];methods=[]
    for i,c in enumerate(candidates):
        pin='';here=spatial.get(i,set())
        if len(c)!=1:method='no_unique_address'
        else:
            p=next(iter(c))
            if len(here)>1:method='ambiguous_coordinate_parcels'
            elif here and p not in here:method='address_coordinate_conflict'
            elif p not in canonical:method='outside_fixed_residential_cohort'
            else:pin=canonical[p];method='address_and_coordinate' if here else 'address_only'
        assigned.append(pin);methods.append(method)
    calls['pin']=assigned;calls['match_method']=methods
    return calls

def run(root=ROOT):
    root=Path(root);OUT.mkdir(parents=True,exist_ok=True)
    calls,types=read_cleaned(root)
    calls['category']=calls['Call Type'].map(types)
    assert calls.category.notna().all()
    matched=match(calls,root)
    matched['date']=pd.to_datetime(matched.Date).dt.strftime('%Y-%m-%d')
    (OUT/'type_categories.json').write_text(json.dumps(types,indent=1,ensure_ascii=False),encoding='utf-8')
    overlap=matched[matched.date.ge(CUTOFF)&matched.pin.ne('')]
    overlap[['date','Time','pin','Call Type','category','Address']].to_csv(OUT/'overlap_2024_check.csv',index=False)
    keep=matched[matched.date.lt(CUTOFF)&matched.pin.ne('')].copy()
    # Call numbers were removed from the cleaned files; this id points to the exact source row.
    keep['number']=['H-'+f.split(' CFS')[0].replace(' ','')+'-'+str(r) for f,r in zip(keep.source_file,keep.source_row)]
    assert keep.number.is_unique
    keep=keep.rename(columns={'Call Type':'type','Address':'address'})
    keep['initiation']='Cit Initiated';keep['source']='cleaned_cfs'
    keep[['number','pin','date','type','initiation','address','source','category']].to_csv(OUT/'matched_calls.csv',index=False)
    before=matched[matched.date.lt(CUTOFF)]
    summary=dict(date_start=before.date.min(),date_end=before.date.max(),cleaned_rows=len(before),matched=len(keep),
        parcels_with_calls=int(keep.pin.nunique()),methods=before.match_method.value_counts().to_dict(),
        by_year={k:int(v) for k,v in keep.date.str[:4].value_counts().sort_index().items()})
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    return summary

if __name__=='__main__':print(json.dumps(run(),indent=2))
