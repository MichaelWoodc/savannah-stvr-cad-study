"""Can calls at a property pick out any STVR, a large STVR, or a large STVR with a given amenity?

Run from the study root after train.py: python -m stvr_call_predictor.amenity_test
This only tests; it does not change models.json.
"""
import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from stvr_call_predictor.features import build, columns
from stvr_call_predictor.train import HERE, ROOT, SEEDS, T, fit, score
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

AMENITIES = {'mention_outdoor': 'outdoor space', 'mention_yard': 'yard or garden', 'mention_patio': 'patio, deck or porch', 'mention_outdoor_dining': 'outdoor dining',
             'mention_grill': 'grill', 'mention_pool': 'swimming pool', 'mention_hot_tub': 'hot tub', 'mention_events': 'events or gatherings', 'mention_fire_pit': 'fire pit', 'mention_bar': 'bar'}
MIN = 25


def main():
    p = pd.read_csv(T / 'parcels.csv', dtype={'pin': str})
    years = pd.read_csv(T / 'years.csv').set_index('address_key').years
    x, info = build(p, pd.read_csv(T / 'calls.csv', dtype=str), pd.read_csv(T / 'links.csv', dtype=str), years)
    q = p.set_index('pin').reindex(x.index)
    v = pd.read_csv(ROOT / 'processed_data/listing_matches/verified_listing_matches.csv', dtype=str)
    guests = pd.to_numeric(v.current_guests, errors='coerce').groupby(v.matched_pin.str.replace(' ', '')).max().reindex(x.index)
    w = pd.read_csv(ROOT / 'selected_plots_2016_2026/word_call_associations/parcel_word_call_inputs.csv', dtype={'pin': str})
    w = w.set_index(w.pin.str.replace(' ', '')).reindex(x.index)
    beds = pd.read_csv(ROOT / 'processed_data/property_size/assessor_property_size.csv', dtype={'pin': str}).set_index('pin').bedrooms.reindex(x.index).clip(upper=7).to_numpy()
    own, stvr, large = info.own_address.to_numpy(), q.stvr.eq(1).to_numpy(), guests.ge(8).to_numpy()
    X0 = x[columns('property', x)].to_numpy()
    block = ((q.e // 300).astype(str) + '_' + (q.n // 300).astype(str)).to_numpy()
    rng = np.random.default_rng(2)
    targets = [('Any STVR', stvr), ('Large STVR (8+ guests)', large)] + [(f'Large, {n}', large & w[c].eq(1).to_numpy()) for c, n in AMENITIES.items()]
    rows = []
    for name, yes in targets:
        use = own & (yes | ~stvr)
        X, y, g, b = X0[use], yes[use].astype(int), block[use], beds[use]
        if y.sum() < MIN:
            rows.append(dict(target=name, stvrs=int(y.sum()))); continue
        runs = []
        for seed in range(SEEDS):
            o = np.zeros(len(y))
            for a, t in StratifiedGroupKFold(5, shuffle=True, random_state=seed).split(X, y, g): o[t] = score(fit(X[a], y[a]), X[t])
            runs.append(o)
        found = lambda y, o, s: y[np.argsort(-o, kind='stable')[:round(len(o) * s)]].sum() / y.sum()
        def same_beds(y, o):  # compare each STVR only with homes that have the same number of bedrooms
            n = d = 0
            for k in range(1, 8):
                m = b == k
                if 0 < y[m].sum() < m.sum(): n += roc_auc_score(y[m], o[m]) * y[m].sum(); d += y[m].sum()
            return n / d
        where = [np.where(g == k)[0] for k in np.unique(g)]
        auc, top = [], []
        for _ in range(400):
            i = np.concatenate([where[j] for j in rng.integers(0, len(where), len(where))])
            if y[i].sum(): auc.append(roc_auc_score(y[i], runs[0][i])); top.append(found(y[i], runs[0][i], .1))
        rows.append(dict(target=name, stvrs=int(y.sum()), other_homes=int((y == 0).sum()), auc=np.mean([roc_auc_score(y, o) for o in runs]), auc_low=np.quantile(auc, .025), auc_high=np.quantile(auc, .975),
            auc_same_bedrooms=np.mean([same_beds(y, o) for o in runs]), found_in_top_10pct=np.mean([found(y, o, .1) for o in runs]), found_low=np.quantile(top, .025), found_high=np.quantile(top, .975),
            correct_in_top_5pct=np.mean([y[np.argsort(-o, kind='stable')[:round(len(o) * .05)]].mean() for o in runs]), correct_at_random=y.mean()))
    r = pd.DataFrame(rows)
    r.to_csv(HERE / 'amenity_test_results.csv', index=False)
    print(r.round(3).to_string())
    d = r[r.auc.notna()].iloc[::-1].reset_index(drop=True)
    fig, ax = plt.subplots(figsize=(11.5, 1.8 + .5 * len(d)))
    ax.barh(d.index, d.found_in_top_10pct * 100, .62, color=['#1d5fb8' if t.startswith('Any') else '#d6751a' for t in d.target])
    ax.errorbar(d.found_in_top_10pct * 100, d.index, xerr=[(d.found_in_top_10pct - d.found_low).clip(lower=0) * 100, (d.found_high - d.found_in_top_10pct).clip(lower=0) * 100], fmt='none', ecolor='#374151', capsize=3, lw=1.2)
    for i, t in d.iterrows(): ax.text(max(t.found_high, t.found_in_top_10pct) * 100 + 1, i, f'{t.found_in_top_10pct * 100:.0f}%   AUC {t.auc:.2f}', va='center', fontsize=10, color='#1f2937')
    ax.axvline(10, color='#4b5563', ls='--', lw=1.5, label='Picking at random: 10%')
    ax.set_yticks(d.index, [f'{t.target}  (n={t.stvrs})' for t in d.itertuples()])
    ax.set_xlabel('Share of these STVRs found by checking the 10% of homes the model scores highest')
    ax.set_xlim(0, max(d.found_high) * 100 + 16); ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(decimals=0))
    ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='x', alpha=.2); ax.set_axisbelow(True); ax.legend(frameon=False, loc='lower right')
    ax.set_title('Can calls at a property pick out an STVR, a large STVR, or a large STVR with a given amenity?', fontsize=12.5, x=.35)
    fig.text(.5, .01, 'AUC: 0.50 is a coin flip, 1.00 is perfect. Lines are 95% ranges. Tested on blocks the model never saw. Amenity groups overlap.', ha='center', fontsize=9, color='#4b5563')
    fig.tight_layout(rect=(0, .03, 1, 1)); fig.savefig(HERE / 'amenity_test.png', dpi=160)


if __name__ == '__main__': main()
