#!/usr/bin/env python3
"""FME-24 song-held-out evaluation of published Eq. 2 and acoustic baselines.

Run: python3 evaluate_eq2.py [--annotations /path/to/features.csv --metadata /path/to/datasheet.csv]
Requires numpy, pandas, scipy, scikit-learn, matplotlib, openpyxl.
Downloads only two pinned CSVs if paths are omitted; verifies SHA-256 in either case.
No copyrighted audio is downloaded. Outputs are written beside this script.
"""
from __future__ import annotations

import argparse
import hashlib
import re
import tempfile
import urllib.request
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

BASE = ('https://raw.githubusercontent.com/rubycrocker/FME-24-dataset/'
        'a26893cc1fc49f46f82df07c7714e23f819628e5/2026-csvs/')
SOURCES = {
    'annotations': ('librosa_features_full_fme_dataset_MARCH_2026_NC.csv',
                    'e25c6425edba957999503eba9a81653dd18d78aa3fd1a2a046f3ad0fbdf37c9a'),
    'metadata': ('film-emotion-music-datasheet-275.csv',
                 'ae2d2b8e7815313b202c842d75d6648d80e918968943b1e7b35cfbc109588f4c'),
}
SEEDS = [17, 29, 43, 71, 101]
N_FOLDS = 5
N_BOOT = 2000
BASE_FREQ_HZ = 440.0  # Explicit operational choice; the page does not specify base_freq.
# Explicit alias: datasheet has "Brahm?stra" where the annotation filename says "Brahmastra".
ALIASES = {'kesariyabrahmastrapritamsample1mp3': 'kesariyabrahmstrapritamsample1mp3',
           'kesariyabrahmastrapritamsample2mp3': 'kesariyabrahmstrapritamsample2mp3'}
MULTI = ['bpm', 'spectral_centroid_mean', 'pitch_mean', 'rms', 'zcr',
         'spectral_flatness_mean', 'harmonic_ratio', 'percussive_ratio',
         'onset_density', 'dissonance_mean'] + [f'mfcc_mean_{i}' for i in range(1, 14)]
MODEL_ORDER = ['Training mean', 'Single acoustic', 'Tempo + centroid',
               'Multifeature ridge', 'Eq2 fixed acoustic', 'Eq2 train-calibrated']
COLORS = ['#667085', '#94a3b8', '#0d9488', '#2563eb', '#e11d48', '#ea580c']


def normal(s):
    return re.sub('[^a-z0-9]', '', str(s).lower())


def obtain(kind, supplied, tmp):
    name, expected = SOURCES[kind]
    path = Path(supplied) if supplied else Path(tmp) / name
    if not supplied:
        urllib.request.urlretrieve(BASE + name, path)
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != expected:
        raise ValueError(f'{kind} SHA-256 mismatch: {actual} != {expected}')
    return pd.read_csv(path, low_memory=False)


def join_songs(d, meta):
    # CSV annotation file_path is the normalized original filename ending in
    # "mp3", followed by a second ".mp3"; remove only the latter.
    keys = d.file_path.str.replace(r'\.mp3$', '', regex=True).map(normal)
    sample2 = meta['Sample 2 filename:'].map(normal)
    sample1 = meta['Sample 2 filename:'].str.replace('sample_2', 'sample_1',
                                                      case=False, regex=False).map(normal)
    assert sample2.str.contains('sample2mp3$').all()
    mapping = {}
    for idx, row in meta.iterrows():
        # Duplicate datasheet rows for two Sicario songs must collapse to one song.
        track = ' | '.join(normal(row[c]) for c in
                           ['Track Title ', 'Composer/Artist', 'Film'])
        for key in (sample1.iloc[idx], sample2.iloc[idx]):
            if key in mapping and mapping[key] != track:
                raise ValueError(f'Conflicting metadata key {key}')
            mapping[key] = track
    assert mapping[ALIASES['kesariyabrahmastrapritamsample1mp3']] == mapping[ALIASES['kesariyabrahmastrapritamsample2mp3']]
    keys = keys.replace(ALIASES)
    d = d.copy()
    d['song_id'] = keys.map(mapping)
    excluded = d.loc[d.song_id.isna(), ['file_path']].value_counts().reset_index(name='rows')
    d = d[d.song_id.notna()].copy().reset_index(drop=True)
    if len(d) != 1775 or d.file_path.nunique() != 419:
        raise ValueError('Unexpected join coverage; inspect metadata or upstream revision')
    assert d.groupby('file_path').song_id.nunique().eq(1).all()
    return d, excluded


def folds(group_ids, seed):
    # Randomized, deterministic, greedy balance of songs by annotation count.
    # All annotations of both excerpts of each song stay in one fold.
    songs, counts = np.unique(group_ids, return_counts=True)
    rng = np.random.default_rng(seed)
    order = rng.permutation(len(songs))
    order = order[np.argsort(-counts[order], kind='stable')]
    bin_sizes = np.zeros(N_FOLDS, dtype=int)
    assignment = {}
    for ix in order:
        f = int(np.argmin(bin_sizes))
        assignment[songs[ix]] = f
        bin_sizes[f] += counts[ix]
    fids = np.array([assignment[g] for g in group_ids])
    assert len(set(assignment)) == len(songs)
    return fids


def fitted(train, test, columns, y):
    # Imputation, standardization, ridge parameters and intercept are TRAIN ONLY.
    model = make_pipeline(SimpleImputer(strategy='median'), StandardScaler(),
                          Ridge(alpha=10.0))
    model.fit(train[columns], train[y])
    return model.predict(test[columns])


def predictions(d, target):
    if target == 'valence':
        # Missing pitch makes literal acoustic expression noncomputable. To
        # compare the same outcome rows across all models, restrict all here.
        d = d[d.pitch_mean.notna()].copy().reset_index(drop=True)
    else:
        d = d.copy().reset_index(drop=True)
    x = 0.8 * np.cos(2 * np.pi * d.pitch_mean.to_numpy() / BASE_FREQ_HZ) if target == 'valence' else 0.3 * d.bpm.to_numpy() / 60.0
    if target == 'arousal':
        assert np.isfinite(x).all()
    cols = ['spectral_centroid_mean'] if target == 'valence' else ['bpm']
    output = []
    for seed in SEEDS:
        fold = folds(d.song_id.to_numpy(), seed)
        if d.groupby('song_id').apply(lambda z: len(set(fold[z.index])), include_groups=False).max() != 1:
            raise AssertionError('Song present in two folds')
        for f in range(N_FOLDS):
            tr = d[fold != f]
            te = d[fold == f]
            if set(tr.song_id) & set(te.song_id):
                raise AssertionError('Song leakage')
            y = te[target].to_numpy()
            fixed = x[fold == f]
            cal = fitted(pd.DataFrame({'eq_feature': x[fold != f], target: tr[target]}),
                         pd.DataFrame({'eq_feature': fixed}), ['eq_feature'], target)
            preds = [np.full(len(te), tr[target].mean()),
                     fitted(tr, te, cols, target),
                     fitted(tr, te, ['bpm', 'spectral_centroid_mean'], target),
                     fitted(tr, te, MULTI, target), fixed, cal]
            for model_name, pred in zip(MODEL_ORDER, preds):
                output.append(pd.DataFrame({'target': target, 'seed': seed,
                    'fold': f, 'song_id': te.song_id.to_numpy(), 'actual': y,
                    'model': model_name, 'prediction': pred}))
    out = pd.concat(output, ignore_index=True)
    assert len(out) == len(d)*len(SEEDS)*len(MODEL_ORDER)
    return out, d


def summary(pred, target, rng):
    subset = pred[pred.target == target]
    songs = np.sort(subset.song_id.unique())
    rngidx = rng.integers(0, len(songs), size=(N_BOOT, len(songs)))
    rows = []
    boot_mae = {}
    for name in MODEL_ORDER:
        p = subset[subset.model == name]
        error = p.actual.to_numpy() - p.prediction.to_numpy()
        y = p.actual.to_numpy()
        # Each participant annotation has equal weight; repeats are averaged
        # within song. Bootstrap resamples *songs*, never annotation rows.
        a = pd.DataFrame({'song_id': p.song_id.to_numpy(), 'n': np.ones(len(p)),
                          'abs': np.abs(error), 'sse': error**2, 'y': y, 'y2': y**2})
        aggregates = a.groupby('song_id')[['n', 'abs', 'sse', 'y', 'y2']].sum().reindex(songs)
        q = aggregates.to_numpy()
        sampled = q[rngidx].sum(axis=1)
        bmae = sampled[:, 1] / sampled[:, 0]
        denom = sampled[:, 4] - sampled[:, 3]**2 / sampled[:, 0]
        br2 = 1 - sampled[:, 2] / denom
        boot_mae[name] = bmae
        mae = np.abs(error).mean()
        r2 = 1 - np.sum(error**2) / np.sum((y-y.mean())**2)
        rows.append({'target': target, 'model': name, 'rows_per_repeat': len(p)//len(SEEDS),
             'songs': len(songs), 'repeats': len(SEEDS), 'mae': mae,
             'mae_ci_low': np.quantile(bmae, .025), 'mae_ci_high': np.quantile(bmae, .975),
             'r2': r2, 'r2_ci_low': np.quantile(br2, .025),
             'r2_ci_high': np.quantile(br2, .975)})
    contrasts = []
    observed_mae = {r['model']: r['mae'] for r in rows}
    for model in MODEL_ORDER[1:]:
        delta = boot_mae[model] - boot_mae['Training mean']
        contrasts.append({'target': target, 'model': model,
                          'reference': 'Training mean',
                          'mae_delta': observed_mae[model] - observed_mae['Training mean'],
                          'delta_ci_low': np.quantile(delta, .025),
                          'delta_ci_high': np.quantile(delta, .975)})
    return rows, contrasts


def save_workbook(metrics, contrasts, join, output):
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        metrics.to_excel(writer, sheet_name='Held-out metrics', index=False)
        contrasts.to_excel(writer, sheet_name='MAE vs training mean', index=False)
        join.to_excel(writer, sheet_name='Join and coverage', index=False)
        for ws in writer.book.worksheets:
            ws.freeze_panes = 'C2'
            ws.auto_filter.ref = ws.dimensions
            ws.sheet_view.showGridLines = False
            for cell in ws[1]:
                cell.font = Font(name='Arial', size=10, bold=True, color='FFFFFF')
                cell.fill = PatternFill('solid', fgColor='19344B')
                cell.alignment = Alignment(wrap_text=True)
            ws.row_dimensions[1].height = 32
            for col in ws.columns:
                letter = col[0].column_letter
                max_len = max(len(str(c.value or '')) for c in list(col)[:150])
                ws.column_dimensions[letter].width = min(62, max(13, max_len + 2))
                for cell in list(col)[1:]:
                    cell.font = Font(name='Arial', size=10, color='243447')
                    if isinstance(cell.value, (float, np.floating)):
                        cell.number_format = '0.0000;[Red]-0.0000;0.0000'


def draw(metrics, path):
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10})
    fig, axes = plt.subplots(1, 2, figsize=(12.5, 5.8), sharey=False)
    for ax, target in zip(axes, ['valence', 'arousal']):
        m = metrics[metrics.target == target].set_index('model').loc[MODEL_ORDER]
        yy = np.arange(len(m))
        values = m.mae.to_numpy()
        low = values - m.mae_ci_low.to_numpy()
        high = m.mae_ci_high.to_numpy() - values
        for j, (v, l, h) in enumerate(zip(values, low, high)):
            ax.errorbar(v, j, xerr=np.array([[l], [h]]), fmt='o', capsize=3,
                        markersize=7, color=COLORS[j], elinewidth=1.7)
        ax.set_yticks(yy, MODEL_ORDER)
        ax.invert_yaxis()
        ax.set_xlabel('Held-out MAE (lower is better)')
        ax.set_title(f'{target.title()}  ·  {int(m.songs.iloc[0])} songs, {int(m.rows_per_repeat.iloc[0])} rows')
        ax.grid(axis='x', color='#e2e8f0', linewidth=.8)
        ax.set_axisbelow(True)
        ax.spines[['top', 'right']].set_visible(False)
        ax.set_xlim(left=0)
    fig.suptitle('Equation Two vs acoustic baselines on unseen songs', fontsize=14, weight='bold')
    fig.text(.5, .015, 'Points: pooled out-of-fold row MAE across 5 repeats  ·  Bars: 95% song-cluster bootstrap CI (2,000 draws)\n'
             'Eq2 fixed valence is acoustic-only with M_recall = 0 and base_freq = 440 Hz; it is not the full published valence equation.',
             ha='center', va='bottom', fontsize=9, color='#475569')
    fig.tight_layout(rect=[0, .09, 1, .94])
    fig.savefig(path, dpi=220, bbox_inches='tight')
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--annotations', help='Pinned annotations CSV already downloaded locally')
    parser.add_argument('--metadata', help='Pinned song datasheet CSV already downloaded locally')
    args = parser.parse_args()
    outdir = Path(__file__).resolve().parent
    with tempfile.TemporaryDirectory() as t:
        d = obtain('annotations', args.annotations, t)
        m = obtain('metadata', args.metadata, t)
        joined, excluded = join_songs(d, m)
        result = [predictions(joined, target) for target in ('valence', 'arousal')]
        pred = pd.concat([z[0] for z in result], ignore_index=True)
        rows, contrasts = [], []
        for t in ('valence', 'arousal'):
            a, b = summary(pred, t, np.random.default_rng(20261216))
            rows.extend(a); contrasts.extend(b)
        metrics, differences = pd.DataFrame(rows), pd.DataFrame(contrasts)
        coverage = pd.DataFrame([
            {'item': 'annotation rows in source', 'value': len(d)},
            {'item': 'annotated excerpts in source', 'value': d.file_path.nunique()},
            {'item': 'metadata rows', 'value': len(m)},
            {'item': 'joined annotation rows', 'value': len(joined)},
            {'item': 'joined excerpt IDs', 'value': joined.file_path.nunique()},
            {'item': 'joined unique songs', 'value': joined.song_id.nunique()},
            {'item': 'valence rows with pitch_mean', 'value': len(result[0][1])},
            {'item': 'valence songs with pitch_mean', 'value': result[0][1].song_id.nunique()},
            {'item': 'arousal rows', 'value': len(result[1][1])},
            {'item': 'metadata aliases applied: Kesariya excerpts', 'value': int(joined.file_path.str.contains('kesariya').sum())},
        ] + [{'item': 'excluded: ' + r.file_path, 'value': int(r.rows)}
             for r in excluded.itertuples(index=False)])
        save_workbook(metrics, differences, coverage, outdir / 'eq2_song_heldout_results.xlsx')
        draw(metrics, outdir / 'eq2_song_heldout_errors.png')
        print(metrics.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
        print('\nPaired MAE differences vs training mean:')
        print(differences.to_string(index=False, float_format=lambda x: f'{x:.4f}'))
        print('\nJoin and coverage:')
        print(coverage.to_string(index=False))


if __name__ == '__main__':
    main()
