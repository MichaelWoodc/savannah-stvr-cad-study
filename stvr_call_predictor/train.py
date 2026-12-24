"""Train and test the predictors. Run from the study root: python -m stvr_call_predictor.train"""
from pathlib import Path
import json
import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import StandardScaler
from stvr_call_predictor.features import CATEGORIES, build, columns
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
T = HERE / 'training'
SEEDS = 4
PROFILES = {'property': 'Calls at the property', 'property_and_neighbors': 'Property + neighbors'}
TARGETS = {'any': 'Any STVR', 'large': 'Large STVR (8+ guests)'}


def fit(x, y):
    s = StandardScaler().fit(x)
    return s, LogisticRegression(C=.03, max_iter=3000).fit(s.transform(x), y)


def score(m, x): return m[1].predict_proba(m[0].transform(x))[:, 1]


def top(y, o, share):
    k = max(1, round(len(o) * share))
    return y[np.argsort(-o, kind='stable')[:k]].mean()


def main():
    p = pd.read_csv(T / 'parcels.csv', dtype={'pin': str})
    calls = pd.read_csv(T / 'calls.csv', dtype=str)
    years = pd.read_csv(T / 'years.csv').set_index('address_key').years
    links = pd.read_csv(T / 'links.csv', dtype=str)
    x, info = build(p, calls, links, years)
    q = p.set_index('pin').reindex(x.index)
    v = pd.read_csv(ROOT / 'processed_data/listing_matches/verified_listing_matches.csv', dtype=str)
    guests = pd.to_numeric(v.current_guests, errors='coerce').groupby(v.matched_pin.str.replace(' ', '')).max()
    large = guests.reindex(q.index).ge(8).to_numpy()
    stvr = q.stvr.eq(1).to_numpy()
    own = info.own_address.to_numpy()
    # Test homes are always in different 300 m blocks, or a different district, from the training homes.
    blocks = ((q.e // 300).astype(str) + '_' + (q.n // 300).astype(str)).to_numpy()
    district = KMeans(6, n_init=10, random_state=0).fit_predict(q[['e', 'n']])
    rng = np.random.default_rng(1)
    models, metrics, held = {}, [], pd.DataFrame(index=x.index)
    for target in TARGETS:
        for profile in PROFILES:
            use = (own if profile == 'property' else np.ones(len(x), bool)) & ((~stvr) | large if target == 'large' else True)
            cols = columns(profile, x)
            X, y = x.loc[use, cols].to_numpy(), (large if target == 'large' else stvr)[use].astype(int)
            g, d, o_ = blocks[use], district[use], own[use]
            runs = []
            for seed in range(SEEDS):
                o = np.zeros(len(y))
                for a, b in StratifiedGroupKFold(5, shuffle=True, random_state=seed).split(X, y, g):
                    o[b] = score(fit(X[a], y[a]), X[b])
                runs.append(o)
            o = np.mean(runs, 0)
            held.loc[use, f'{target}_{profile}'] = o
            where = {k: np.where(g == k)[0] for k in np.unique(g)}
            names, boot = list(where), []
            for _ in range(500):
                i = np.concatenate([where[names[j]] for j in rng.integers(0, len(names), len(names))])
                if 0 < y[i].sum() < len(i): boot.append(roc_auc_score(y[i], o[i]))
            far = [roc_auc_score(y[d == k], score(fit(X[d != k], y[d != k]), X[d == k])) for k in range(6) if y[d == k].sum() > 3]
            total = info.own_calls_per_year[use] if profile == 'property' else info.nearby_calls_per_home_year[use]
            metrics.append(dict(target=target, profile=profile, homes=len(y), stvrs=int(y.sum()), random_guess_precision=y.mean(),
                auc=np.mean([roc_auc_score(y, r) for r in runs]), auc_low=np.quantile(boot, .025), auc_high=np.quantile(boot, .975),
                auc_own_address_homes=np.mean([roc_auc_score(y[o_], r[o_]) for r in runs]), auc_call_count_only=roc_auc_score(y, total),
                average_precision=np.mean([average_precision_score(y, r) for r in runs]),
                **{f'top_{int(s*100)}pct_precision': np.mean([top(y, r, s) for r in runs]) for s in (.01, .05, .1, .2)},
                other_district_auc_mean=np.mean(far), other_district_auc_min=min(far), districts_tested=len(far)))
            s, m = fit(X, y)
            models[f'{target}_{profile}'] = dict(target=target, profile=profile, features=cols, mean=s.mean_.tolist(), scale=s.scale_.tolist(),
                coef=m.coef_[0].tolist(), intercept=float(m.intercept_[0]), training_homes=len(y), training_share=float(y.mean()),
                score_percentiles=np.percentile(score((s, m), X), range(101)).tolist())
    metrics = pd.DataFrame(metrics)
    metrics.to_csv(HERE / 'test_results.csv', index=False)
    held.to_csv(T / 'held_out_scores.csv')
    (HERE / 'models.json').write_text(json.dumps(models))
    # Raw call profile: homes with their own address, calls per 100 home-years.
    home = calls[calls.category.isin(CATEGORIES)].merge(q[own].reset_index()[['pin', 'address_key']], on='address_key')
    n = pd.crosstab(home.pin, home.category).reindex(q.index[own], fill_value=0).reindex(columns=CATEGORIES, fill_value=0)
    exposure = q.address_key[own].map(years)
    prof = pd.DataFrame({name: n[mask[own]].sum() / exposure[mask[own]].sum() * 100 for name, mask in
                         {'no_stvr': ~stvr, 'any_stvr': stvr, 'large_stvr': large}.items()})
    for k, mask in {'no_stvr': ~stvr, 'any_stvr': stvr, 'large_stvr': large}.items(): prof[k + '_calls'] = n[mask[own]].sum()
    prof.to_csv(HERE / 'call_profiles.csv')
    plot(metrics)
    pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30)
    print(metrics.round(3).T.to_string()); print(prof.round(1).to_string())


def plot(m):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5.8))
    ink, muted = '#1f2937', '#6b7280'
    for ax, target in zip(axes, TARGETS):
        d = m[m.target.eq(target)].set_index('profile')
        for j, (prof, color) in enumerate(zip(PROFILES, ['#1d5fb8', '#d6751a'])):
            vals = [d.loc[prof, f'top_{s}pct_precision'] * 100 for s in (5, 10, 20)]
            b = ax.bar(np.arange(3) + (j - .5) * .34, vals, .32, color=color, label=PROFILES[prof])
            ax.bar_label(b, fmt='%.0f%%', padding=3, color=ink, fontsize=11)
        base = d.random_guess_precision.mean() * 100
        ax.axhline(base, color=muted, ls='--', lw=1.5, label=f'Picking at random: about {base:.0f}%')
        ax.set_xticks(range(3), ['Top 5%', 'Top 10%', 'Top 20%']); ax.set_xlabel('Homes the model scores highest')
        ax.set_title(f'{TARGETS[target]}\nAccuracy score (AUC) ' + ' and '.join(f'{d.loc[k, "auc"]:.2f}' for k in PROFILES) + '; 0.50 is a coin flip', fontsize=11.5)
        ax.spines[['top', 'right']].set_visible(False); ax.grid(axis='y', alpha=.2); ax.set_axisbelow(True)
        ax.set_ylim(0, max(d.top_5pct_precision.max(), d.top_10pct_precision.max()) * 140); ax.legend(frameon=False, loc='upper right')
        ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(decimals=0))
    axes[0].set_ylabel('Share that really are STVRs')
    fig.suptitle('Can police calls alone pick out short-term rentals?', fontsize=15)
    fig.text(.5, .01, 'Tested on homes in blocks the model never saw. Calls from 2016-09-27 to 2026-10-16. The two panels use different scales.', ha='center', fontsize=9, color=muted)
    fig.tight_layout(rect=(0, .035, 1, .98)); fig.savefig(HERE / 'prediction_results.png', dpi=160); plt.close(fig)


if __name__ == '__main__': main()
