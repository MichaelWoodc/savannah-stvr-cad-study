"""List study homes whose police calls can be measured.

Police records give a building address. When several parcels share that address (condos, mostly), a call
cannot be tied to one of them, so the study credits it to none. Those homes are unmeasured, not quiet,
and must not be counted as homes with zero calls. Run: python -m processing.measurable_homes
"""
import json
import pandas as pd
from processing.cad_normalization import normalize_cad_address
from processing.extended_period import ROOT, MEASURABLE


def run():
    d = pd.read_csv(ROOT/'neighborhood_occupancy_plots/digest_parcel_addresses.csv', dtype=str).fillna('')
    d['key'] = [normalize_cad_address(a)['street_building_candidate_key'] for a in d.PropAddress_Full]
    d['n'] = d.key.map(d.key.value_counts())
    study = json.loads((ROOT/'data.js').read_text(encoding='utf-8-sig').split('=', 1)[1].strip().rstrip(';'))
    pins = {f['properties']['pin'].replace(' ', '') for f in study['parcels']['features']}
    own = sorted(d.parcel_key[d.key.ne('') & d.n.eq(1) & d.parcel_key.isin(pins)])
    pd.DataFrame({'pin': own}).to_csv(MEASURABLE, index=False)
    print(len(own), 'of', len(pins), 'study homes have an address of their own')


if __name__ == '__main__': run()
