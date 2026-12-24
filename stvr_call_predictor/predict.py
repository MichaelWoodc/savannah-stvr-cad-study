"""Score homes by how much their police calls look like a short-term rental's.

python predict.py --parcels parcels.csv --calls calls.csv --links links.csv --years 5 --out scores.csv

See README.md for the file formats. Works on its own: copy this folder into any project.
"""
from pathlib import Path
import argparse
import json
import sys
import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from features import CATEGORIES, build  # noqa: E402


def prepare_calls(calls):
    c = calls.copy()
    if 'initiation' in c: c = c[c.initiation.str.startswith('Cit', na=False)]
    if 'category' not in c:
        types = {k.upper().strip(): v for k, v in json.loads((HERE / 'call_types.json').read_text(encoding='utf-8')).items()}
        c['category'] = c.call_type.str.upper().str.strip().map(types)
        lost = c.category.isna()
        if lost.any(): print(f'Skipped {lost.sum():,} of {len(c):,} calls whose type is not a nuisance or crime type the model knows:', dict(c.call_type[lost].value_counts().head(8)), file=sys.stderr)
        if lost.all(): raise ValueError('No call types were recognized. Add a category column; see README.md.')
    return c[c.category.isin(CATEGORIES)]


def predict(parcels, calls, links, years):
    """years: how many years the calls cover (a number, or a Series by address_key)."""
    parcels, calls = parcels.copy(), prepare_calls(calls)
    for d in (parcels, calls):
        if 'address_key' not in d:
            from addresses import address_key
            d['address_key'] = d.address.map({a: address_key(a) for a in d.address.unique()})
    bad = parcels.address_key.isna() | parcels.address_key.eq('')
    if bad.any(): print(f'Left out {bad.sum():,} parcels with no usable address', file=sys.stderr)
    parcels = parcels[~bad]
    found = calls.address_key.isin(parcels.address_key)
    print(f'{found.sum():,} of {len(calls):,} calls are at a listed home', file=sys.stderr)
    if not found.any(): raise ValueError('No call matched a home address.')
    x, info = build(parcels, calls[found], links, years)
    out = info.copy()
    for name, m in json.loads((HERE / 'models.json').read_text()).items():
        z = (x[m['features']].to_numpy() - np.array(m['mean'])) / np.array(m['scale'])
        s = 1 / (1 + np.exp(-(z @ np.array(m['coef']) + m['intercept'])))
        s = pd.Series(s, index=x.index)
        if m['profile'] == 'property': s = s.where(info.own_address)  # units in shared buildings have no calls of their own
        out[f'{name}_score'] = s
        out[f'{name}_rank_pct'] = s.rank(pct=True).mul(100).round(1)
    return out.sort_values('large_property_and_neighbors_score', ascending=False)


if __name__ == '__main__':
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ('parcels', 'calls', 'links', 'out'): a.add_argument('--' + n, required=True)
    a.add_argument('--years', required=True, help='years the calls cover, or a CSV with address_key,years')
    a = a.parse_args()
    read = lambda f: pd.read_csv(f, dtype=str)
    try: years = float(a.years)
    except ValueError: years = pd.read_csv(a.years).set_index('address_key').years
    parcels = read(a.parcels)
    if 'homes_at_address' in parcels: parcels['homes_at_address'] = parcels.homes_at_address.astype(int)
    r = predict(parcels, read(a.calls), read(a.links), years)
    r.to_csv(a.out)
    print(f'Scored {len(r):,} homes -> {a.out}')
