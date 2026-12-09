"""Per-theme ordered sub-theme rules, and mobile device type."""
from __future__ import annotations

import re

DESCRIPTION_CHARS = 400
# The sub-theme of a ticket no rule of its theme matches, so of every ticket of a theme with no sub-theme rules
# (the onsite tool leaves it blank).
UNSPECIFIED = 'Unspecified'
# iPad before iOS: an iPad model often names its OS ("iPad Air (iOS 17)").
MODEL_DEVICE_HINTS = [(re.compile(r'(?i)android'), 'Android'), (re.compile(r'(?i)ipad|tablet'), 'iPad'),
                      (re.compile(r'(?i)iphone|\biOS\b'), 'iPhone')]

KNOWN_DEVICES = {n.lower(): n for _, n in MODEL_DEVICE_HINTS}


class SubthemeClassifier:
    def __init__(self, st: dict):
        self.rules = {theme: [(s['name'], re.compile(s['pattern'])) for s in rules]
                      for theme, rules in (st.get('subthemes') or {}).items()}
        self.device_re = re.compile(st['device_pattern'])

    def subtheme(self, theme: str, short: str, description: str) -> str:
        text = f'{short} {description[:DESCRIPTION_CHARS]}'
        for name, pat in self.rules.get(theme, []):
            if pat.search(text):
                return name
        return UNSPECIFIED

    def device(self, description: str, model: str) -> str:
        m = self.device_re.search(description)
        # The captured word is free text: only a known device type may become a sub-theme, or a
        # name typed into the device line would reach the aggregates-only snapshot.
        if m and (m.group(1) or '').lower() in KNOWN_DEVICES:
            return KNOWN_DEVICES[m.group(1).lower()]
        # Tablet or phone assets sometimes lack the device line; the model still names the type.
        for pat, name in MODEL_DEVICE_HINTS:
            if pat.search(model):
                return name
        return 'Unknown'
