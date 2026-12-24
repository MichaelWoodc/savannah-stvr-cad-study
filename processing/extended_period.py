"""data.js study payload with its calls replaced by the full 2016-2026 matched call set."""
from pathlib import Path
import json
import pandas as pd

ROOT=Path(__file__).resolve().parents[1]
MEASURABLE=ROOT/'processed_data/full_period_calls/measurable_homes.csv'

def load(start=None,end=None,measurable_only=False):
    """start/end (YYYY-MM-DD) limit the window; used for sensitivity checks.
    measurable_only drops homes that share an address with other parcels; see processing/measurable_homes.py."""
    x=json.loads((ROOT/'data.js').read_text(encoding='utf-8-sig').split('=',1)[1].strip().rstrip(';'))
    folder=ROOT/'processed_data/full_period_calls'
    coverage=json.loads((folder/'coverage.json').read_text())
    calls=pd.read_csv(folder/'combined_calls.csv',dtype=str).fillna('')
    start=max(start or '',coverage['date_start']);end=min(end or '9999',coverage['date_end'])
    calls=calls[calls.date.between(start,end)&~calls.type.str.contains('PARKING COMPLAINT',case=False)&calls.initiation.eq('Cit Initiated')]
    if measurable_only:
        keep=set(pd.read_csv(MEASURABLE,dtype=str).pin)
        x['parcels']['features']=[f for f in x['parcels']['features'] if f['properties']['pin'].replace(' ','') in keep]
        calls=calls[calls.pin.str.replace(' ','').isin(keep)]
    x['calls']=calls.to_dict('records')
    days=(pd.Timestamp(end)-pd.Timestamp(start)).days+1
    x['summary']=dict(x['summary'],date_start=start,date_end=end,exposure_days=days,exposure_years=days/365.25)
    return x
