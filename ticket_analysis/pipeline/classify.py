"""Platform first, then theme (category, then keywords on short text, then on long text)."""
from __future__ import annotations

import re

BASIS_CATEGORY = 'category'
BASIS_SHORT = 'keyword-short'
BASIS_LONG = 'keyword-long'
BASIS_NONE = 'none'
BASIS_PLATFORM = 'platform'


# Category values from the rules are stripped because load.normalize strips Category 3 in the data: a quoted
# 'Mobile MDM ' or 'Wi-Fi ' would otherwise never match.
class PlatformClassifier:
    def __init__(self, prules: list[dict]):
        self.rules = [(p['platform'],
                       re.compile(p['model_pattern']) if p.get('model_pattern') else None,
                       {str(c).strip() for c in p.get('categories') or []},
                       re.compile(p['description_pattern']) if p.get('description_pattern') else None)
                      for p in prules]

    def __call__(self, model: str, category3: str, description: str) -> str:
        for platform, model_re, cats, desc_re in self.rules:
            if model_re and model_re.search(model):
                return platform
            if category3 in cats:
                return platform
            if desc_re and desc_re.search(description):
                return platform
        return 'macOS'


class ThemeClassifier:
    """Category map, then ordered keyword rules. Returns (theme, basis)."""

    def __init__(self, category_map: dict, generic_categories: list, keyword_rules: list[dict], unclassified: str):
        self.cat_to_theme = {}
        for theme, cats in category_map.items():
            for c in cats or []:
                # str(): an unquoted YAML number (365) would otherwise never equal the text in Category 3.
                self.cat_to_theme.setdefault(str(c).strip(), theme)
        self.generic = {('' if g is None else str(g).strip()) for g in generic_categories}
        self.keyword_rules = [(kr['theme'], re.compile(kr['pattern'])) for kr in keyword_rules]
        self.unclassified = unclassified

    @classmethod
    def from_rules(cls, th: dict) -> ThemeClassifier:
        return cls(th['category_map'], th['generic_categories'], th['keyword_rules'], th['unclassified_theme'])

    def __call__(self, category3: str, short: str, long: str) -> tuple[str, str]:
        return self.match(category3, short, long)[:2]

    def match(self, category3: str, short: str, long: str) -> tuple[str, str, int]:
        """(theme, basis, keyword rule number from 1, or 0 when no keyword rule decided it)."""
        if category3 not in self.generic and category3 in self.cat_to_theme:
            return self.cat_to_theme[category3], BASIS_CATEGORY, 0
        for basis, text in ((BASIS_SHORT, short), (BASIS_LONG, long)):
            for i, (theme, pat) in enumerate(self.keyword_rules, 1):
                if pat.search(text):
                    return theme, basis, i
        return self.unclassified, BASIS_NONE, 0


def mobile_classifier(mobile: dict | None) -> ThemeClassifier | None:
    if not mobile:
        return None
    return ThemeClassifier(mobile.get('category_map') or {}, mobile.get('generic_categories') or [''],
                           mobile.get('keyword_rules') or [], mobile.get('unclassified_theme', 'Mobile / other'))
