"""Rebuild the training tables from the study files. License data is used only for the label.

Run from the study root: python -m stvr_call_predictor.training_data
"""
from collections import defaultdict
from pathlib import Path
import json
import pandas as pd
from pyproj import Transformer
from shapely.geometry import shape
from processing.cad_normalization import normalize_cad_address
from processing.historical_calls import read_cleaned, parcel_index

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(__file__).resolve().parent / 'training'
SPLIT = '2024-09-21'  # cleaned police files before, published extract from here on
norm = lambda v: str(v).replace(' ', '').upper()
key = lambda a: normalize_cad_address(a)['street_building_candidate_key']


def run():
    OUT.mkdir(exist_ok=True)
    study = json.loads((ROOT / 'data.js').read_text(encoding='utf-8-sig').split('=', 1)[1].strip().rstrip(';'))
    props = {norm(f['properties']['pin']): f for f in study['parcels']['features']}
    digest = pd.read_csv(ROOT / 'neighborhood_occupancy_plots/digest_parcel_addresses.csv', dtype=str).fillna('')
    use = dict(zip(digest.parcel_key, digest.Commercial_Cat))
    at = defaultdict(set)
    for r in digest.itertuples():
        k = key(r.PropAddress_Full)
        if k: at[k].add(r.parcel_key)
    where = {p: k for k, s in at.items() for p in s}
    listings = pd.read_csv(ROOT / 'processed_data/listing_matches/verified_listing_matches.csv', dtype=str)
    listed = set(listings.matched_pin.dropna().map(norm))
    to_m = Transformer.from_crs(4326, 32617, always_xy=True).transform
    rows = []
    for p, f in props.items():
        c = shape(f['geometry']).centroid
        e, n = to_m(c.x, c.y)
        # An address also used by a commercial, hotel or exempt parcel cannot be read as calls to homes.
        # Residential extras (a condo's common area, for example) are fine; the address then counts as shared.
        k = where.get(p, '')
        rows.append(dict(pin=p, address_key=k, stvr=int(f['properties']['licensed'] or p in listed), e=round(e), n=round(n),
                         homes_at_address=len(at[k]) if k else 0,
                         mixed=bool(k) and any(q not in props and use[q] != 'RES' for q in at[k])))
    parcels = pd.DataFrame(rows)
    print('dropped: no address', int(parcels.address_key.eq('').sum()), '| address shared with a commercial, hotel or exempt parcel', int(parcels.mixed.sum()))
    parcels = parcels[parcels.address_key.ne('') & ~parcels.mixed].drop(columns='mixed')
    keys = set(parcels.address_key)

    old, types = read_cleaned(ROOT)
    old['date'] = pd.to_datetime(old.Date).dt.strftime('%Y-%m-%d')
    old = old[old.date.lt(SPLIT)].copy()
    look = {a: key(a) for a in old.Address.unique()}
    old['address_key'] = old.Address.map(look)
    old = old[old.address_key.isin(keys)].reset_index(drop=True)
    old['category'] = old['Call Type'].map(types)
    old['time'], old['type'] = old.Time, old['Call Type']
    # Same rule as the study: coordinates may not contradict the address.
    from shapely import points
    tree, pins = parcel_index(ROOT)
    has = old.index[old.Lat.notna() & old.Lon.notna()]
    i, g = tree.query(points(old.Lon[has].to_numpy(float), old.Lat[has].to_numpy(float)), predicate='intersects')
    here = defaultdict(set)
    for a, b in zip(i, g): here[has[a]].add(pins[b])
    ok = [not here.get(j) or bool(here[j] & at[k]) for j, k in zip(old.index, old.address_key)]
    print('cleaned calls at study addresses', len(old), '| coordinate conflicts dropped', len(ok) - sum(ok))
    old = old[ok]
    new = pd.DataFrame(study['calls'])
    new = new[new.initiation.eq('Cit Initiated')]
    kept = json.loads((ROOT / 'processed_data/historical_calls/type_categories.json').read_text(encoding='utf-8'))
    new['category'] = [kept.get(t, c) for t, c in zip(new.type, new.category)]
    new['time'] = ''
    new['address_key'] = new.pin.map(norm).map(where)
    single = {k for k in keys if len(at[k]) == 1}
    new = new[new.address_key.isin(single)]
    calls = pd.concat([old, new])[['address_key', 'date', 'time', 'type', 'category']]
    calls = calls[calls.category.isin(set(kept.values()))]
    start, end = calls.date.min(), study['summary']['date_end']
    full = ((pd.Timestamp(end) - pd.Timestamp(start)).days + 1) / 365.25
    part = (pd.Timestamp(SPLIT) - pd.Timestamp(start)).days / 365.25
    # The later extract left out calls at addresses shared by several parcels, so those have fewer years.
    years = pd.DataFrame({'address_key': sorted(keys)})
    years['years'] = [full if k in single else part for k in years.address_key]
    have = set(parcels.pin)
    links = {(p, norm(q)) for p in have for q in props[p]['properties']['neighbor_pins'] if norm(q) in have}
    links |= {(b, a) for a, b in links}
    links = pd.DataFrame(sorted(links), columns=['pin', 'neighbor_pin'])
    for name, d in dict(parcels=parcels, calls=calls, years=years, links=links).items(): d.to_csv(OUT / f'{name}.csv', index=False)
    print(len(parcels), 'homes,', parcels.stvr.sum(), 'STVRs |', len(calls), 'calls', start, end, '| years', round(full, 2), round(part, 2), '| links', len(links))


if __name__ == '__main__': run()
