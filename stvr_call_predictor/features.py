"""Turn police calls into per-parcel call profiles. Needs only pandas and numpy.

Used by both train.py and predict.py, so a prediction always gets the features the model learned.

parcels: pin, address_key      one row per home (no commercial, no hotels)
         homes_at_address      optional; homes at that address when some are missing from the table
calls:   address_key, date, category      citizen-initiated calls only
links:   pin, neighbor_pin      homes sharing a property edge, both directions

Homes with the same address_key (condos, apartments in one building) are treated as one building:
a call there cannot be tied to one unit, so it counts as a building call, never as the unit's own call.
"""
import numpy as np
import pandas as pd

CATEGORIES = ['Noise / loud parties', 'Disturbance / nuisance', 'Fights / physical disturbances',
              'Suspicious activity / person / vehicle', 'Trespass / unwanted person', 'Burglary',
              'Theft / vehicle theft', 'Property damage / vandalism', 'Domestic disturbances',
              'Gunfire / shooting reports', 'Threats / harassment / stalking', 'Property checks / alarms',
              'Assaults / stabbings', 'Sexual offenses', 'Robbery / holdup / abduction']
PARTY = CATEGORIES[:3]
MEASURES = CATEGORIES + ['party_weekend', 'other_weekend']


def _rates(calls, years):
    """Calls per year for each address and measure. years: one number, or a Series by address_key."""
    c = calls[calls.category.isin(CATEGORIES)]
    out = pd.crosstab(c.address_key, c.category).reindex(columns=CATEGORIES, fill_value=0).astype(float)
    weekend = pd.to_datetime(c.date).dt.dayofweek.ge(4)  # Friday to Sunday
    party = c.category.isin(PARTY)
    out['party_weekend'] = c[weekend & party].groupby('address_key').size().reindex(out.index).fillna(0)
    out['other_weekend'] = c[weekend & ~party].groupby('address_key').size().reindex(out.index).fillna(0)
    y = years.reindex(out.index) if isinstance(years, pd.Series) else years
    return out.div(y, axis=0) if isinstance(years, pd.Series) else out / y


def _profile(r, prefix):
    """Log rates, plus the mix of calls. Shares are pulled toward 0 when there are few calls."""
    f = np.log1p(r * 10)
    f.columns = [f'{prefix}: {c}' for c in r.columns]
    total = r[CATEGORIES].sum(axis=1)
    party = r[PARTY].sum(axis=1)
    f[f'{prefix}: all calls'] = np.log1p(total * 10)
    f[f'{prefix}: any call'] = total.gt(0).astype(float)
    f[f'{prefix}: party share'] = party / (total + .2)
    return f


def build(parcels, calls, links, years):
    """Return (features, info) indexed by pin. info says whether the home has its own address."""
    p = parcels.drop_duplicates('pin').set_index('pin')
    if p.address_key.isna().any() or p.address_key.eq('').any():
        raise ValueError('Every parcel needs an address_key; drop those without one.')
    size = p.address_key.value_counts()
    if 'homes_at_address' in p:
        size = size.combine(p.groupby('address_key').homes_at_address.max(), max)
    shared = p.address_key.map(size).gt(1)
    rates = _rates(calls, years).reindex(size.index).fillna(0.)

    own = rates.reindex(p.address_key).set_axis(p.index)
    own[shared] = 0.

    # Nearby addresses: each neighboring address once, plus the home's own building when shared.
    l = links[links.pin.isin(p.index) & links.neighbor_pin.isin(p.index)]
    near = pd.DataFrame({'pin': l.pin.to_numpy(), 'key': p.address_key.reindex(l.neighbor_pin).to_numpy()})
    near = near[near.key.to_numpy() != p.address_key.reindex(near.pin).to_numpy()]
    building = pd.DataFrame({'pin': p.index[shared], 'key': p.address_key[shared].to_numpy()})
    near = pd.concat([near, building]).drop_duplicates()
    homes = size.reindex(near.key).to_numpy(float)
    totals = rates.reindex(near.key).reset_index(drop=True).groupby(near.pin.to_numpy()).sum()
    count = pd.Series(homes).groupby(near.pin.to_numpy()).sum()
    group = totals.div(count, axis=0).reindex(p.index).fillna(0.)   # calls per nearby home per year

    x = pd.concat([_profile(own, 'own'), _profile(group, 'nearby')], axis=1)
    x['own calls not measurable'] = shared.astype(float)
    info = pd.DataFrame({'own_address': ~shared, 'nearby_homes': count.reindex(p.index).fillna(0),
                         'own_calls_per_year': own[CATEGORIES].sum(axis=1),
                         'nearby_calls_per_home_year': group[CATEGORIES].sum(axis=1)})
    return x, info


def columns(profile, x):
    """Feature names for a profile: 'property' or 'property_and_neighbors'."""
    return [c for c in x if c.startswith('own:')] if profile == 'property' else list(x)
