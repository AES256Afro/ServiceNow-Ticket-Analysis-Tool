"""Run the whole classification over a loaded frame."""
from __future__ import annotations

import re
import time
from dataclasses import dataclass, field

import pandas as pd

from .classify import BASIS_PLATFORM, PlatformClassifier, ThemeClassifier, mobile_classifier
from .clean import Cleaner, find_template_lines
from .rules import Rules
from .subthemes import SubthemeClassifier
from .tags import Tagger, knowledge_articles


@dataclass
class RunInfo:
    rules_version: str
    rows: int
    template_lines: int
    template_lines_removed: int
    seconds: float
    source_files: list[str] = field(default_factory=list)


def classify_themes(df: pd.DataFrame, rules: Rules) -> pd.DataFrame:
    """Platform, theme, basis, sub-theme and mobile theme only."""
    th = rules.themes
    plat = PlatformClassifier(th['platform'])
    theme_of = ThemeClassifier.from_rules(th)
    sub = SubthemeClassifier(rules.subthemes)
    mob = mobile_classifier(rules.mobile)
    # Contact details (an "Email:" line, an address) say nothing about the subject but match subject
    # keywords; the rules may name text to remove from all three text fields before the theme, sub-theme and
    # mobile theme rules read them. Platform, device type and the tags read the text with these patterns left in.
    ignore = [re.compile(p) for p in th.get('ignore_patterns') or []]
    # A category or keyword rule may name a platform's theme. The ticket then belongs to that platform: left on
    # macOS it would count as a Mac ticket and put an out-of-scope theme in the Mac ranking.
    theme_platform = {th['platform_theme'][p]: p for p in ('windows', 'mobile') if p in th['platform_theme']}

    def strip(text: str) -> str:
        # Empty matches (x*, a lookahead) are left alone: a space at each would split every word
        # apart, and no fixed test string can show every pattern that matches empty text somewhere.
        for pat in ignore:
            text = pat.sub(lambda m: ' ' if m.group() else '', text)
        return text

    platforms, themes, bases, rule_nos, subs, mthemes = [], [], [], [], [], []
    for model, cat, short, desc, close in zip(df['model'], df['Category 3'], df['Short description'],
                                              df['Description'], df['Close notes']):
        p = plat(model, cat, desc)
        # Device detection reads the description before ignore_patterns run: the "Type of Device (iPad | iPhone)"
        # line it needs can sit next to contact details that a pattern removes.
        raw_desc = desc
        if ignore:
            short, desc, close = strip(short), strip(desc), strip(close)
        if p == 'macOS':
            t, b, n = theme_of.match(cat, short, f'{desc} {close}')
            # The basis stays the rule's (category or keyword), which says what moved the ticket.
            p = theme_platform.get(t, p)
        else:
            t, b, n = th['platform_theme'][p], BASIS_PLATFORM, 0
        if p == 'macOS':
            s = sub.subtheme(t, short, desc)
            m = ''
        else:
            s = sub.device(raw_desc, model) if p == 'mobile' else 'Windows'
            m = mob(cat, short, f'{desc} {close}')[0] if (mob and p == 'mobile') else ''
        platforms.append(p)
        themes.append(t)
        bases.append(b)
        rule_nos.append(n)
        subs.append(s)
        mthemes.append(m)
    # theme_rule: which keyword rule (from 1) decided the theme, so a wrong match can be traced to its pattern.
    return pd.DataFrame({'platform': platforms, 'theme': themes, 'theme_basis': bases, 'theme_rule': rule_nos,
                         'subtheme': subs, 'mobile_theme': mthemes}, index=df.index)


def analyze(df: pd.DataFrame, rules: Rules,
            source_files: list[str] | None = None, evidence: bool = True) -> tuple[pd.DataFrame, RunInfo]:
    """Classify, clean and tag every ticket.

    source_files is every loaded file (the load report's list). Without it the list comes from the
    surviving rows, which leaves out a file whose rows were all duplicates of another's. evidence=False leaves
    tag_evidence empty, for a run whose snippets nobody reads (the Rule tuning preview).
    """
    t0 = time.perf_counter()
    out = df.copy()
    cls = classify_themes(out, rules)
    out[list(cls)] = cls
    tc = rules.themes['template_cleaning']
    tmpl = find_template_lines(out, tc)
    cleaner = Cleaner(tmpl, tc)
    tagger = Tagger(rules.tags, evidence)
    def text(col: str) -> list[str]:
        clean = cleaner if col in tc['applies_to'] else (lambda v: str(v or ''))
        return [clean(v) for v in out[col]]
    wn, ac = text('Work notes'), text('Additional comments')
    done = {'Work notes': wn, 'Additional comments': ac}
    # In the order tags.yaml lists the fields: a tag's evidence is its first match, and the default order
    # puts the close note first.
    tag_text = ['\n'.join(parts) for parts in zip(*(done[c] if c in done else text(c) for c in rules.tag_fields))]
    tagged = [tagger(t) for t in tag_text]
    out['clean_work_notes'] = wn
    out['clean_comments'] = ac
    out['tags'] = [t for t, _ in tagged]
    out['tag_evidence'] = [e for _, e in tagged]
    out['low_info'] = [(not t) and tagger.is_low_information(c) for (t, _), c in zip(tagged, out['Close notes'])]
    out['kb_articles'] = [knowledge_articles(w, a) for w, a in zip(out['Work notes'], out['Additional comments'])]
    out['week'] = out['Created'].dt.to_period('W-SUN').dt.start_time
    out['month'] = out['Created'].dt.to_period('M').dt.start_time
    if source_files is not None:
        files = list(source_files)
    elif 'source_file' in out:
        files = sorted(out['source_file'].unique().tolist())
    else:
        files = []
    info = RunInfo(rules_version=rules.version, rows=len(out), template_lines=len(tmpl),
                   template_lines_removed=cleaner.lines_removed, seconds=round(time.perf_counter() - t0, 2),
                   source_files=files)
    return out, info
