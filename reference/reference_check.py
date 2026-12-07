"""Reference pipeline and acceptance check for the ticket analysis tool.

Runs the example rules (rules_example/*.yaml) over the synthetic export and scores the
result against ground_truth.csv. The app you build must reproduce these scores (same
rules, same input -> same numbers). This file is a minimal reference, not the product.

Usage:  python reference_check.py [--export ../synthetic_data/synthetic_export.xlsx]
                                  [--truth ../synthetic_data/ground_truth.csv]
                                  [--rules ../rules_example] [--json results.json]
Exit code 0 when every acceptance threshold passes, 1 otherwise.
"""
import argparse, json, re, sys, datetime as dt
from collections import Counter
from pathlib import Path
import pandas as pd, yaml

HERE = Path(__file__).resolve().parent
THRESHOLDS = {'platform_accuracy': 0.99, 'theme_accuracy': 0.95, 'subtheme_accuracy': 0.90,
              'tag_micro_precision': 0.95, 'tag_micro_recall': 0.95, 'release_excess_tolerance': 0.35}

# ---------- PII scan (also used by the app before any export) ----------
PII_PATTERNS = {
    'email': re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'),
    'phone': re.compile(r'\(?\b\d{3}\)?[ .-]?\d{3}[ .-]\d{4}\b'),
    'ticket_number': re.compile(r'\b(?:INC|RITM|REQ|PRB|CHG)\d{7,}\b'),
}
def scrub(text: str) -> str:
    """Replace personal data and ticket numbers with placeholders."""
    if not isinstance(text, str): return text
    for name, pat in PII_PATTERNS.items():
        text = pat.sub(f'[{name.upper()}]', text)
    return text
def pii_hits(df: pd.DataFrame, cols) -> Counter:
    c = Counter()
    for col in cols:
        for v in df[col].dropna().astype(str):
            for name, pat in PII_PATTERNS.items():
                if pat.search(v): c[name] += 1
    return c

# ---------- rules ----------
def load_rules(d: Path) -> dict:
    r = {n: yaml.safe_load(open(d / f'{n}.yaml')) for n in ('themes', 'tags', 'subthemes', 'releases')}
    versions = {r[n]['version'] for n in r}
    assert len(versions) == 1, f'rule files disagree on version: {versions}'
    return r

def model_of(asset) -> str:
    return str(asset).split(' - ', 1)[1] if ' - ' in str(asset) else str(asset)

def classify_platform(row, prules) -> str:
    for p in prules:
        if re.search(p['model_pattern'], model_of(row['Asset'])): return p['platform']
        if row['Category 3'] in p.get('categories', []): return p['platform']
        if p.get('description_pattern') and re.search(p['description_pattern'], str(row['Description'])): return p['platform']
    return 'macOS'

def classify_theme(row, th) -> str:
    cat = '' if pd.isna(row['Category 3']) else row['Category 3']
    if cat not in th['generic_categories']:
        for theme, cats in th['category_map'].items():
            if cat in cats: return theme
    for field in (str(row['Short description']), f"{row['Description']} {row['Close notes']}"):
        for rule in th['keyword_rules']:
            if re.search(rule['pattern'], field): return rule['theme']
    return th['unclassified_theme']

def classify_subtheme(row, theme, st) -> str:
    text = f"{row['Short description']} {str(row['Description'])[:400]}"
    for s in st['subthemes'].get(theme, []):
        if re.search(s['pattern'], text): return s['name']
    return 'Unspecified'

def template_lines(df, tc) -> set:
    seen = Counter()
    for col in tc['applies_to']:
        for v in df[col].fillna(''):
            seen.update({ln.strip() for ln in str(v).splitlines() if ln.strip()})
    return {ln for ln, n in seen.items() if n >= tc['min_repeat_tickets'] and len(ln) >= tc['min_length']}

def clean(text, tmpl, tc) -> str:
    drop = re.compile('|'.join(tc['always_drop_patterns']))
    return '\n'.join(ln for ln in str(text).splitlines() if ln.strip() and ln.strip() not in tmpl and not drop.search(ln))

def tag(text, tags) -> list:
    return sorted(t for t, pat in tags.items() if re.search(pat, text))

# ---------- release impact ----------
def bdays_from(start: dt.date, n: int, forward=True) -> list:
    out, d, step = [], start, dt.timedelta(days=1 if forward else -1)
    if not forward: d -= step
    while len(out) < n:
        if d.weekday() < 5: out.append(d)
        d += step
    return out if forward else out[::-1]

def release_impact(mac: pd.DataFrame, rel: dict, baseline_days=20) -> list:
    daily = mac.groupby(mac.Created.dt.date).size()
    windows = {r['name']: bdays_from(dt.date.fromisoformat(str(r['start'])), r['rollout_business_days']) for r in rel['releases']}
    busy = {d for w in windows.values() for d in w}
    out = []
    for r in rel['releases']:
        w = windows[r['name']]
        base_days = [d for d in bdays_from(w[0], baseline_days + 15, forward=False) if d not in busy][-baseline_days:]
        base = sum(daily.get(d, 0) for d in base_days) / len(base_days)
        actual = sum(daily.get(d, 0) for d in w)
        out.append({'name': r['name'], 'start': str(w[0]), 'business_days': len(w), 'baseline_per_day': round(base, 1),
                    'window_per_day': round(actual / len(w), 1), 'pct_change': round(100 * (actual / len(w) / base - 1), 1),
                    'excess_tickets': round(actual - base * len(w))})
    return out

# ---------- main ----------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--export', default=HERE.parent / 'synthetic_data' / 'synthetic_export.xlsx')
    ap.add_argument('--truth', default=HERE.parent / 'synthetic_data' / 'ground_truth.csv')
    ap.add_argument('--expected', default=HERE.parent / 'synthetic_data' / 'expected_results.json')
    ap.add_argument('--rules', default=HERE.parent / 'rules_example')
    ap.add_argument('--json', default=None)
    a = ap.parse_args()
    R = load_rules(Path(a.rules)); th = R['themes']
    df = pd.read_excel(a.export, sheet_name=0, dtype=str)
    df['Created'] = pd.to_datetime(df['Created'])
    truth = pd.read_csv(a.truth, dtype=str).fillna('').set_index('Number')
    expected = json.load(open(a.expected))

    df['platform'] = df.apply(classify_platform, axis=1, prules=th['platform'])
    df['theme'] = [th['platform_theme'][p] if p != 'macOS' else classify_theme(r, th) for p, (_, r) in zip(df.platform, df.iterrows())]
    dev = re.compile(R['subthemes']['device_pattern'])
    df['subtheme'] = [(m.group(1) if (m := dev.search(str(r['Description']))) else 'Unknown') if r['platform'] == 'mobile'
                      else 'Windows' if r['platform'] == 'windows' else classify_subtheme(r, r['theme'], R['subthemes'])
                      for _, r in df.iterrows()]
    tc = th['template_cleaning']; tmpl = template_lines(df, tc)
    df['tag_text'] = [f"{r['Close notes']}\n{clean(r['Work notes'], tmpl, tc)}\n{clean(r['Additional comments'], tmpl, tc)}" for _, r in df.iterrows()]
    df['tags'] = [tag(t, R['tags']['tags']) if p == 'macOS' else [] for t, p in zip(df.tag_text, df.platform)]

    j = df.set_index('Number').join(truth)
    mac = j[j.true_platform == 'macOS']
    plat_acc = (j.platform == j.true_platform).mean()
    theme_acc = (mac.theme == mac.true_theme).mean()
    sub_acc = (mac.subtheme == mac.true_subtheme).mean()
    tp = fp = fn = 0; per_tag = {}
    for pred, true in zip(mac.tags, mac.true_tags):
        p, t = set(pred), set(true.split(';')) - {''}
        tp += len(p & t); fp += len(p - t); fn += len(t - p)
        for x in p | t:
            s = per_tag.setdefault(x, [0, 0, 0]); s[0] += x in p and x in t; s[1] += x in p and x not in t; s[2] += x in t and x not in p
    prec, rec = tp / max(tp + fp, 1), tp / max(tp + fn, 1)
    android = int(((j.platform == 'mobile') & (j.subtheme == 'Android')).sum())

    rel = release_impact(df[df.platform == 'macOS'], R['releases'])
    planted = {r['name']: r['extra_tickets_total'] for r in expected['planted_releases']}
    # Tolerance: 35% of the planted surge, or 3 standard deviations of day-to-day (Poisson) noise
    # over the window, whichever is larger. Larger exports have noisier absolute counts.
    for r in rel:
        r['planted_excess'] = planted[r['name']]
        r['tolerance'] = round(max(THRESHOLDS['release_excess_tolerance'] * planted[r['name']], 3 * (r['baseline_per_day'] * r['business_days']) ** 0.5))
    rel_ok = all(abs(r['excess_tickets'] - r['planted_excess']) <= r['tolerance'] for r in rel)

    pii_before = pii_hits(df, ['Description', 'Work notes', 'Additional comments', 'Close notes'])
    scrubbed = df[['Description', 'Work notes', 'Additional comments', 'Close notes']].map(scrub)
    pii_after = pii_hits(scrubbed, scrubbed.columns)

    checks = {'platform_accuracy': bool(plat_acc >= THRESHOLDS['platform_accuracy']),
              'theme_accuracy': bool(theme_acc >= THRESHOLDS['theme_accuracy']),
              'subtheme_accuracy': bool(sub_acc >= THRESHOLDS['subtheme_accuracy']),
              'tag_micro_precision': prec >= THRESHOLDS['tag_micro_precision'],
              'tag_micro_recall': rec >= THRESHOLDS['tag_micro_recall'],
              'android_count_matches': android == expected['android_tickets'],
              'release_excess_within_tolerance': rel_ok,
              'pii_scrub_removes_all': sum(pii_before.values()) > 0 and sum(pii_after.values()) == 0}
    res = {'rules_version': th['version'], 'rows': len(df), 'by_platform': dict(Counter(df.platform)), 'android_tickets': android,
           'platform_accuracy': round(plat_acc, 4), 'theme_accuracy': round(theme_acc, 4), 'subtheme_accuracy': round(sub_acc, 4),
           'tag_micro_precision': round(prec, 4), 'tag_micro_recall': round(rec, 4),
           'per_tag': {k: {'precision': round(v[0] / max(v[0] + v[1], 1), 3), 'recall': round(v[0] / max(v[0] + v[2], 1), 3)} for k, v in sorted(per_tag.items())},
           'mac_by_theme': dict(Counter(mac.theme).most_common()),
           'template_lines_removed': len(tmpl), 'releases': rel,
           'pii_rows_before_scrub': dict(pii_before), 'pii_rows_after_scrub': dict(pii_after),
           'checks': checks, 'passed': all(checks.values())}
    misses = mac[mac.theme != mac.true_theme]
    if len(misses):
        res['theme_confusions_top5'] = [f'{t} -> {p}: {n}' for (t, p), n in Counter(zip(misses.true_theme, misses.theme)).most_common(5)]
    if a.json: json.dump(res, open(a.json, 'w'), indent=2, default=str)
    print(json.dumps({k: res[k] for k in res if k not in ('per_tag', 'mac_by_theme')}, indent=2, default=str))
    sys.exit(0 if res['passed'] else 1)

if __name__ == '__main__':
    main()
