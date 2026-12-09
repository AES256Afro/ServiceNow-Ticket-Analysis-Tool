"""Load, validate and save the versioned YAML rule set."""
from __future__ import annotations

import datetime as dt
import difflib
import getpass
import os
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from .regex_guard import backtracking_problem

REQUIRED_FILES = ('themes', 'tags', 'subthemes', 'releases')
OPTIONAL_FILES = ('mobile', 'playbook')
VERSION_LINE = re.compile(r'^version:.*$', re.MULTILINE)
# Starts with a letter, digit or underscore: '.' or '..' would name history/ itself or its parent.
VERSION_RE = re.compile(r'\w[\w.\-]*')
VERSION_HELP = 'use letters, digits, ".", "-" and "_", starting with a letter, digit or "_"'
# The shipped rule files are a few kilobytes; a cap keeps a stray export or log in the folder from filling memory.
MAX_RULE_BYTES = 2_000_000


class RulesError(ValueError):
    pass


class _RuleLoader(yaml.SafeLoader):
    """safe_load that refuses a key written twice in one mapping.

    PyYAML keeps the last of two equal keys without a word, so a second "vpn_reinstall:" added by hand would
    silently replace the first pattern.
    """


def _unique_mapping(loader, node, deep=False):
    seen = set()
    for key_node, _ in node.value:
        if key_node.tag == 'tag:yaml.org,2002:merge':
            continue
        key = loader.construct_object(key_node, deep=True)
        try:
            repeated = key in seen
            seen.add(key)
        except TypeError:  # an unhashable key; construct_mapping reports it
            continue
        if repeated:
            raise yaml.constructor.ConstructorError(None, None, f'key {key!r} appears more than once',
                                                    key_node.start_mark)
    return loader.construct_mapping(node, deep=deep)


_RuleLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


@dataclass
class Rules:
    themes: dict
    tags: dict
    subthemes: dict
    releases: dict
    mobile: dict | None = None
    playbook: dict | None = None
    texts: dict[str, str] = field(default_factory=dict)
    source: str = ''

    @property
    def version(self) -> str:
        return str(self.themes['version'])

    @property
    def release_list(self) -> list:
        return self.releases.get('releases') or []

    @property
    def tag_fields(self) -> tuple[str, ...]:
        """The export fields the tag rules read, in reading order."""
        return tuple(self.tags.get('tag_fields') or DEFAULT_TAG_FIELDS)

    @property
    def theme_groups(self) -> dict[str, list[str]]:
        """Named sets of themes reported together (themes.yaml theme_groups); a theme is in at most one."""
        return dict(self.themes.get('theme_groups') or {})

    @property
    def expected_tags(self) -> dict[str, list[str]]:
        """Tags a theme's notes should carry (tags.yaml expected_tags): the share lacking one is a documentation
        gap, a fact the notes should record but do not."""
        return {k: list(v) for k, v in (self.tags.get('expected_tags') or {}).items()}

    @property
    def unclassified_warning_share(self) -> float:
        """Share of Mac tickets left unclassified above which the rules probably do not fit the data."""
        return float(self.themes.get('unclassified_warning_share', DEFAULT_UNCLASSIFIED_WARNING_SHARE))


def _check_regex(problems: list, where: str, pattern) -> re.Pattern | None:
    """The compiled pattern, or None after recording why it cannot be used."""
    if not isinstance(pattern, str) or not pattern:
        problems.append(f'{where}: pattern must be non-empty text, got {pattern!r}')
        return None
    try:
        rx = re.compile(pattern)
    except re.error as e:
        problems.append(f'{where}: invalid regex {pattern!r} ({e})')
        return None
    if slow := backtracking_problem(pattern):
        problems.append(f'{where}: pattern {pattern!r}: {slow}')
        return None
    return rx


def validate(r: Rules) -> list[str]:
    try:
        return _validate(r)
    except (AttributeError, TypeError, KeyError) as e:
        # A list where a mapping belongs (or the reverse) must come back as a rules problem,
        # not a crash of the screen that applied the draft.
        return [f'rules have an unexpected shape ({type(e).__name__}: {e}); compare with the shipped rule files']


def _validate(r: Rules) -> list[str]:
    # Patterns are only compiled once every document has the shape the classifiers expect.
    # The playbook names themes, sub-themes and tags, so it is checked once those are known to be sound.
    return _structure_problems(r) or _pattern_problems(r) or _playbook_problems(r)


def _shape(problems: list, where: str, value, kind: type) -> bool:
    if not isinstance(value, kind):
        problems.append(f'{where}: expected a {"mapping" if kind is dict else "list"}, got {type(value).__name__}')
        return False
    return True


# Rules written for the data leave few Mac tickets without a theme; several times this share is what the wrong
# rule set looks like (themes.yaml may set its own unclassified_warning_share).
DEFAULT_UNCLASSIFIED_WARNING_SHARE = 0.03
# A year of business days: longer is a typo, and the release screen and phase search are sized for it.
MAX_ROLLOUT_DAYS = 260
# The export's free-text fields. template_cleaning.applies_to names the ones cleaned before tagging and
# tags.yaml tag_fields the ones the tag rules read. The low-information flag reads the close note as written,
# whether or not it is cleaned for tagging.
TEXT_FIELDS = ('Short description', 'Description', 'Close notes', 'Work notes', 'Additional comments')
DEFAULT_TAG_FIELDS = ('Close notes', 'Work notes', 'Additional comments')
# The other columns of the workbook sheets that have a column per theme (Monthly by theme, Follow-up 30d) or per
# tag (Tag matrix): a theme or tag with one of these names would overwrite that column or stop the export.
RESERVED_NAMES = {'theme': ('month', 'partial', 'from'), 'tag': ('theme',)}


def _structure_problems(r: Rules) -> list[str]:
    problems = []
    for n in REQUIRED_FILES + OPTIONAL_FILES:
        doc = getattr(r, n)
        if doc is not None and not _shape(problems, f'{n}.yaml', doc, dict):
            return problems
    versions = {n: str(getattr(r, n).get('version')) for n in REQUIRED_FILES + OPTIONAL_FILES
                if getattr(r, n) is not None}
    if len(set(versions.values())) != 1:
        problems.append(f'rule files disagree on version: {versions}')
    elif not VERSION_RE.fullmatch(next(iter(versions.values()))):
        # The version names a folder under history/, so it must not carry path parts.
        problems.append(f'version {next(iter(versions.values()))!r}: {VERSION_HELP}')
    th = r.themes
    for key in ('platform', 'platform_theme', 'category_map', 'generic_categories', 'keyword_rules',
                'unclassified_theme', 'template_cleaning'):
        if key not in th:
            problems.append(f'themes.yaml: missing key {key!r}')
    if problems:
        return problems
    _theme_map_problems(problems, 'themes.yaml', th, required=True)
    if r.mobile:
        _theme_map_problems(problems, 'mobile.yaml', r.mobile)
    share = th.get('unclassified_warning_share', DEFAULT_UNCLASSIFIED_WARNING_SHARE)
    if isinstance(share, bool) or not isinstance(share, (int, float)) or not 0 <= share <= 1:
        problems.append(f'themes.yaml unclassified_warning_share: expected a share from 0 to 1, got {share!r}')
    tc = th['template_cleaning']
    if _shape(problems, 'themes.yaml template_cleaning', tc, dict):
        for k in ('applies_to', 'min_repeat_tickets', 'min_length'):
            if k not in tc:
                problems.append(f'themes.yaml template_cleaning: missing key {k!r}')
            # bool is an int in Python; "true" would read as 1 and turn every line into template text.
            elif k != 'applies_to' and (isinstance(tc[k], bool) or not isinstance(tc[k], int) or tc[k] < 1):
                problems.append(f'themes.yaml template_cleaning.{k}: expected a whole number of 1 or more, '
                                f'got {tc[k]!r}')
        # A plain string would be read letter by letter and a misspelt column skipped: either way template
        # detection stops with no error while the methodology note still says templates were removed.
        cols = tc.get('applies_to')
        if cols is not None and _shape(problems, 'themes.yaml template_cleaning.applies_to', cols, list):
            for c in cols:
                if c not in TEXT_FIELDS:
                    problems.append(f'themes.yaml template_cleaning.applies_to: {c!r} is not one of '
                                    + ', '.join(TEXT_FIELDS))
        # A single string would be read character by character, each one a pattern that drops nearly every line.
        drops = tc.get('always_drop_patterns')
        if drops is not None and _shape(problems, 'themes.yaml template_cleaning.always_drop_patterns', drops, list):
            for i, pat in enumerate(drops):
                if not isinstance(pat, str):
                    problems.append(f'themes.yaml template_cleaning.always_drop_patterns[{i}]: expected a pattern, '
                                    f'got {pat!r}')
    if _shape(problems, 'themes.yaml platform', th['platform'], list) and \
            _shape(problems, 'themes.yaml platform_theme', th['platform_theme'], dict):
        for i, p in enumerate(th['platform']):
            if not _shape(problems, f'themes.yaml platform[{i}]', p, dict):
                continue
            if p.get('categories') is not None:
                _shape(problems, f'themes.yaml platform[{i}].categories', p['categories'], list)
            # The pipeline treats these two by name (device sub-themes, the Windows count); another name would
            # be classified but counted nowhere.
            if p.get('platform') not in ('mobile', 'windows'):
                problems.append(f'themes.yaml platform: {p.get("platform")!r} is not one of mobile, windows')
            elif p.get('platform') not in th['platform_theme']:
                problems.append(f'themes.yaml platform_theme: no theme for platform {p.get("platform")!r}')
        problems += _platform_theme_problems(th)
    if th.get('ignore_patterns') is not None and _shape(problems, 'themes.yaml ignore_patterns', th['ignore_patterns'], list):
        for i, pat in enumerate(th['ignore_patterns']):
            if not isinstance(pat, str):
                problems.append(f'themes.yaml ignore_patterns[{i}]: expected a pattern, got {pat!r}')
    _shape(problems, 'tags.yaml tags', r.tags.get('tags') or {}, dict)
    fields = r.tags.get('tag_fields')
    if fields is not None and _shape(problems, 'tags.yaml tag_fields', fields, list):
        # An empty list would fall back to the default fields without a word.
        if not fields:
            problems.append('tags.yaml tag_fields: name at least one field, or leave the key out')
        for f in fields:
            if f not in TEXT_FIELDS:
                problems.append(f'tags.yaml tag_fields: {f!r} is not one of ' + ', '.join(TEXT_FIELDS))
        if len({str(f) for f in fields}) != len(fields):
            problems.append('tags.yaml tag_fields: a field is listed more than once')
    for theme, rules in (r.subthemes.get('subthemes') or {}).items():
        if _shape(problems, f'subthemes.yaml subthemes.{theme}', rules, list):
            for s in rules:
                if _shape(problems, f'subthemes.yaml subthemes.{theme} entry', s, dict) and \
                        not ({'name', 'pattern'} <= set(s)):
                    problems.append(f'subthemes.yaml subthemes.{theme}: entry needs name and pattern')
    if not problems:
        problems += _name_problems(r)
    if not problems:
        problems += _group_problems(r)
    if not problems:
        problems += _expected_problems(r)
    return problems


def _platform_theme_problems(th: dict) -> list[str]:
    """A rule that names a platform theme moves its tickets to that platform, so the theme must say which."""
    pt = th['platform_theme']
    mobile, windows = pt.get('mobile'), pt.get('windows')
    problems = []
    if th.get('unclassified_theme') in (mobile, windows) and th.get('unclassified_theme') is not None:
        problems.append(f'themes.yaml unclassified_theme: {th["unclassified_theme"]!r} is a platform theme, so every '
                        'ticket no rule matches would leave macOS; give unclassified tickets their own theme')
    if mobile is None or mobile != windows:
        return problems
    used = [f'category_map.{t}' for t in th.get('category_map') or {} if t == mobile]
    used += [f'keyword_rules[{i}]' for i, kr in enumerate(th.get('keyword_rules') or [])
             if isinstance(kr, dict) and kr.get('theme') == mobile]
    if used:
        problems.append(f'themes.yaml {used[0]}: {mobile!r} is the theme of both mobile and windows, so a rule that '
                        'names it cannot say which platform the ticket moves to; give each platform its own theme')
    return problems


def _playbook_problems(r: Rules) -> list[str]:
    from .focus import KINDS, PLACEHOLDER_RE, PLACEHOLDERS, PLAY_FIELDS, PLAY_KEYS, PLAY_MEASURES
    from .privacy import describe, export_hits
    problems: list[str] = []
    plays = (r.playbook or {}).get('plays') or []
    if not _shape(problems, 'playbook.yaml plays', plays, list):
        return problems
    themes = _theme_names(r.themes)
    subs = {s['name'] for rules in (r.subthemes.get('subthemes') or {}).values() if isinstance(rules, list)
            for s in rules if isinstance(s, dict) and 'name' in s}
    tags = set(r.tags.get('tags') or {})
    for i, play in enumerate(plays):
        where = f'playbook.yaml plays[{i}]'
        if not _shape(problems, where, play, dict):
            continue
        if isinstance(play.get('name'), str) and play['name'].strip():
            # Plays get reordered, so the name is what finds the one a message is about.
            where += f' ({play["name"].strip()!r})'
        if not isinstance(play.get('name'), str) or not play['name'].strip():
            problems.append(f'{where}: name must be non-empty text')
        for key in play:
            if key not in PLAY_FIELDS:
                # "keep:" for "keeps:" would otherwise drop the security requirement without a word.
                problems.append(f'{where}: unknown field {key!r}; use {", ".join(sorted(PLAY_FIELDS))}')
        if play.get('kind', 'action') not in KINDS:
            problems.append(f'{where}: kind must be one of {", ".join(KINDS)}, got {play.get("kind")!r}')
        text = play.get('suggest')
        if not isinstance(text, str) or not text.strip():
            problems.append(f'{where}: suggest must be non-empty text')
        if 'keeps' in play and (not isinstance(play['keeps'], str) or not play['keeps'].strip()):
            problems.append(f'{where}: keeps must be non-empty text')
        for key in ('suggest', 'keeps'):
            for ph in PLACEHOLDER_RE.findall(play[key]) if isinstance(play.get(key), str) else []:
                if ph not in PLACEHOLDERS:
                    problems.append(f'{where}: unknown placeholder {{{ph}}} in {key}; use one of '
                                    f'{", ".join(sorted(PLACEHOLDERS))}')
        refs = play.get('guidance', [])
        refs = refs if isinstance(refs, list) else [refs]
        if any(not isinstance(g, str) or not g.strip() for g in refs):
            problems.append(f'{where}: guidance must be text or a list of texts')
        # These texts go into the findings report and the snapshot, whose privacy check refuses the whole document
        # for "Password: never shared" or a four-part version; here the message can name the play and the field.
        # Whitespace collapsed, as the exports print it: a line break can hide a label from its value.
        for part, value in [('suggest', play.get('suggest')), ('keeps', play.get('keeps'))] + [
                ('guidance', g) for g in refs]:
            found = export_hits(' '.join(value.split())) if isinstance(value, str) else {}
            if found:
                problems.append(f'{where}: {part} would stop the findings report and the snapshot: {describe(found)}')
        when = play.get('when') or {}
        if not _shape(problems, f'{where} when', when, dict):
            continue
        for key, value in when.items():
            if key not in PLAY_KEYS:
                problems.append(f'{where} when: unknown condition {key!r}; use one of {", ".join(sorted(PLAY_KEYS))}')
            elif key in PLAY_MEASURES or key == 'min_tag_rate':
                if isinstance(value, bool) or not isinstance(value, (int, float)):
                    problems.append(f'{where} when {key}: must be a number, got {value!r}')
                # At 0 every listed tag would count as present, including ones the problem does not carry.
                elif key == 'min_tag_rate' and not 0 < value <= 1:
                    problems.append(f'{where} when min_tag_rate: must be a share above 0 and at most 1 '
                                    f'(0.5 means 50%), got {value!r}')
            else:
                names = value if isinstance(value, list) else [value]
                if not names:
                    problems.append(f'{where} when {key}: name at least one {key}, or leave the condition out')
                known = {'theme': themes, 'subtheme': subs, 'tag': tags}[key]
                for v in names:
                    if v not in known:
                        # A misspelt name would make the play silently never fire.
                        problems.append(f'{where} when {key}: {v!r} is not a {key} in the rules'
                                        + _near(v, known, key))
        if 'min_tag_rate' in when and 'tag' not in when:
            problems.append(f'{where} when: min_tag_rate needs a tag')
    return problems


NAME_FILES = {'theme': ('themes', 'themes.yaml'), 'subtheme': ('sub-themes', 'subthemes.yaml'),
              'tag': ('tags', 'tags.yaml')}


def _near(name, known: set, kind: str) -> str:
    """"; did you mean 'Backup'?", else the names to pick from when there are few, else the file that lists them."""
    names = sorted(map(str, known))
    close = difflib.get_close_matches(str(name), names, n=1, cutoff=0.6)
    if close:
        return f'; did you mean {close[0]!r}?'
    many, file = NAME_FILES[kind]
    return f'; the {many} are {", ".join(names)}' if len(names) <= 20 else f'; {file} lists the {many}'


def _theme_names(th: dict) -> set:
    names = {th.get('unclassified_theme')}
    names |= set(th.get('category_map') or {})
    names |= {kr.get('theme') for kr in th.get('keyword_rules') or [] if isinstance(kr, dict)}
    return {n for n in names if n}


def _theme_map_problems(problems: list, where: str, doc: dict, required: bool = False) -> None:
    # A plain string where a list belongs is read letter by letter: the tickets it should route fall through to
    # keywords or another platform with no error. themes.yaml must fill these keys (left empty, the classifier
    # failed on a trial ticket with a message that named nothing); mobile.yaml may leave them empty.
    cm = doc.get('category_map')
    if (required or cm is not None) and _shape(problems, f'{where} category_map', cm, dict):
        for theme, cats in cm.items():
            if cats is not None:
                _shape(problems, f'{where} category_map.{theme}', cats, list)
    for key in ('generic_categories', 'keyword_rules'):
        if required or doc.get(key) is not None:
            _shape(problems, f'{where} {key}', doc.get(key), list)


def _name_problems(r: Rules) -> list[str]:
    # YAML reads an unquoted 2031 or yes as a number or boolean; a theme or tag name that is not text loads fine
    # and then breaks sorting and the snapshot's labels.
    th, names = r.themes, []
    names += [('themes.yaml category_map', k, 'theme') for k in th['category_map'] or {}]
    names += [('themes.yaml keyword_rules theme', kr.get('theme'), 'theme') for kr in th['keyword_rules']
              if isinstance(kr, dict) and 'theme' in kr]
    names += [(f'themes.yaml platform_theme.{k}', v, 'theme') for k, v in th['platform_theme'].items()]
    names.append(('themes.yaml unclassified_theme', th['unclassified_theme'], 'theme'))
    names += [('tags.yaml tags', k, 'tag') for k in r.tags.get('tags') or {}]
    for theme, rules in (r.subthemes.get('subthemes') or {}).items():
        names.append(('subthemes.yaml subthemes', theme, 'theme'))
        names += [(f'subthemes.yaml subthemes.{theme} name', e['name'], 'subtheme') for e in rules]
    from .privacy import describe, export_hits
    problems = []
    for where, name, kind in names:
        if not isinstance(name, str):
            problems.append(f'{where}: {name!r} is not text; put it in quotes')
        elif not name.strip():
            # A blank theme reads as "no theme" to the drills, which then open every ticket.
            problems.append(f'{where}: a {kind} name must not be blank')
        elif name in RESERVED_NAMES.get(kind, ()):
            problems.append(f'{where}: {name!r} is a column name in the exported workbook; rename the {kind}')
        # The findings report and the snapshot print these names and refuse the whole document over one hit.
        elif found := export_hits(name):
            problems.append(f'{where}: the {kind} name {name!r} would stop the findings report and the snapshot: '
                            f'{describe(found)}')
    return problems


def _group_problems(r: Rules) -> list[str]:
    groups = r.themes.get('theme_groups')
    if groups is None:
        return []
    problems: list[str] = []
    if not _shape(problems, 'themes.yaml theme_groups', groups, dict):
        return problems
    from .privacy import describe, export_hits
    themes = _theme_names(r.themes)
    seen: dict = {}
    for name, members in groups.items():
        where = f'themes.yaml theme_groups.{name}'
        if not isinstance(name, str) or not name.strip():
            problems.append(f'themes.yaml theme_groups: group name {name!r} must be non-empty text; put it in quotes')
            continue
        if found := export_hits(name):
            problems.append(f'{where}: the group name would stop the findings report and the snapshot: '
                            f'{describe(found)}')
        if name in themes:
            # The group's row and the theme's row would carry the same name in the tables.
            problems.append(f'{where}: {name!r} is also a theme; give the group another name')
        if not isinstance(members, list) or not members:
            problems.append(f'{where}: list at least one theme, for example [Backup, Printing (Mac side)]')
            continue
        for t in members:
            if t not in themes:
                # A misspelt member would leave its tickets out of the group's total with no other sign.
                problems.append(f'{where}: {t!r} is not a theme in the rules' + _near(t, themes, 'theme'))
            elif t in seen:
                # Group totals are added up and compared; a theme in two would count its tickets twice.
                problems.append(f'{where}: {t!r} is already in group {seen[t]!r}; a theme belongs to one group')
            else:
                seen[t] = name
    return problems


def _expected_problems(r: Rules) -> list[str]:
    exp = r.tags.get('expected_tags')
    if exp is None:
        return []
    problems: list[str] = []
    if not _shape(problems, 'tags.yaml expected_tags', exp, dict):
        return problems
    themes = _theme_names(r.themes) | set((r.themes.get('platform_theme') or {}).values())
    tags = set(r.tags.get('tags') or {})
    for theme, want in exp.items():
        where = f'tags.yaml expected_tags.{theme}'
        if theme not in themes:
            # A misspelt theme would report no gap at all, which reads as notes that record everything.
            problems.append(f'{where}: {theme!r} is not a theme in the rules' + _near(theme, themes, 'theme'))
            continue
        if not isinstance(want, list) or not want:
            problems.append(f'{where}: list at least one tag, for example [account_unlock]')
            continue
        for t in want:
            if t not in tags:
                problems.append(f'{where}: {t!r} is not a tag in tags.yaml' + _near(t, tags, 'tag'))
        if len(set(map(str, want))) < len(want):
            problems.append(f'{where}: a tag is listed more than once')
    return problems


def _pattern_problems(r: Rules) -> list[str]:
    from .privacy import describe, export_hits
    problems = []
    th = r.themes
    for i, p in enumerate(th.get('platform') or []):
        for k in ('model_pattern', 'description_pattern'):
            if p.get(k):
                _check_regex(problems, f'themes.yaml platform[{i}].{k}', p[k])
    for where, doc in (('themes.yaml', th), ('mobile.yaml', r.mobile or {})):
        for i, kr in enumerate(doc.get('keyword_rules') or []):
            if not isinstance(kr, dict) or 'theme' not in kr or 'pattern' not in kr:
                problems.append(f'{where} keyword_rules[{i}]: needs theme and pattern')
            else:
                _check_regex(problems, f'{where} keyword_rules[{i}]', kr['pattern'])
    for i, pat in enumerate(th.get('ignore_patterns') or []):
        _check_regex(problems, f'themes.yaml ignore_patterns[{i}]', pat)
    for i, pat in enumerate(th.get('template_cleaning', {}).get('always_drop_patterns') or []):
        _check_regex(problems, f'themes.yaml template_cleaning.always_drop_patterns[{i}]', pat)
    for name, pat in (r.tags.get('tags') or {}).items():
        rx = _check_regex(problems, f'tags.yaml {name}', pat)
        # A stray "|" or a pattern that is all optional tags every ticket, and a tagged ticket is never
        # low-information; theme and sub-theme patterns may match anything on purpose (a ".*" fallback).
        if rx is not None and rx.search('') is not None:
            problems.append(f'tags.yaml {name}: pattern {pat!r} matches empty text, so it would tag every '
                            'ticket (look for a stray "|" or a pattern that is all optional)')
    if r.tags.get('low_information_pattern'):
        _check_regex(problems, 'tags.yaml low_information_pattern', r.tags['low_information_pattern'])
    rx = _check_regex(problems, 'subthemes.yaml device_pattern', r.subthemes.get('device_pattern', ''))
    if rx is not None and rx.groups < 1:
        problems.append('subthemes.yaml device_pattern: needs one capture group for the device name')
    for theme, rules in (r.subthemes.get('subthemes') or {}).items():
        for s in rules:
            _check_regex(problems, f'subthemes.yaml {theme}/{s.get("name")}', s.get('pattern', ''))
    names = [str(rel.get('name')).strip() for rel in r.release_list if isinstance(rel, dict)]
    # Release windows are keyed by name, so a repeated name would give both releases one window.
    for n in sorted({n for n in names if names.count(n) > 1}):
        problems.append(f'releases.yaml: release name {n!r} is used more than once')
    for i, rel in enumerate(r.release_list):
        try:
            dt.date.fromisoformat(str(rel['start']))
            days = rel['rollout_business_days']
            # int() would read true as 1 and 2.9 as 2, a shorter window than written.
            if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_ROLLOUT_DAYS:
                problems.append(f'releases.yaml releases[{i}]: rollout_business_days must be 1 to {MAX_ROLLOUT_DAYS}')
            # Names key the release windows and label every chart, so only plain text or a number will do.
            if not isinstance(rel['name'], (str, int)) or isinstance(rel['name'], bool) or not str(rel['name']).strip():
                problems.append(f'releases.yaml releases[{i}]: name must be non-empty text or a number')
            elif found := export_hits(str(rel['name'])):
                # "Profile 10.2.3.4 rollout" loaded, ranked and charted, and then stopped the findings report.
                problems.append(f'releases.yaml releases[{i}]: the release name {str(rel["name"])!r} would stop the '
                                f'findings report and the snapshot: {describe(found)}')
        except (KeyError, ValueError, TypeError) as e:
            problems.append(f'releases.yaml releases[{i}]: {type(e).__name__} {e}')
    return problems


def rules_from_texts(texts: dict[str, str], source: str = '') -> Rules:
    """Parse rule YAML from strings. Raises RulesError listing every problem found."""
    docs = {}
    for name in REQUIRED_FILES + OPTIONAL_FILES:
        if name not in texts:
            if name in REQUIRED_FILES:
                raise RulesError(f'missing rule file {name}.yaml' + (f' in {source}' if source else ''))
            continue
        try:
            docs[name] = yaml.load(texts[name], Loader=_RuleLoader) or {}
        except yaml.MarkedYAMLError as e:
            raise RulesError(_yaml_problem(name, texts[name], e)) from e
        except yaml.YAMLError as e:
            raise RulesError(f'{name}.yaml: {e}') from e
        except RecursionError:
            raise RulesError(f'{name}.yaml is nested too deeply to read') from None
    r = Rules(**docs, texts=dict(texts), source=source)
    problems = validate(r) or _trial_run(r)
    if problems:
        raise RulesError('\n'.join(problems))
    return r


# The parser's wording for the commonest hand-editing mistakes, said as what to change.
_YAML_HINTS = (
    ("found character '\\t'", 'the line has a tab; YAML indents with spaces only'),
    ('expected <block end>', 'the line is indented differently from the lines around it; the keys of one entry '
                             'line up under each other'),
    ('mapping values are not allowed', 'a value holds a colon and a space; put the value in quotes'),
)


def _yaml_problem(name: str, text: str, e: yaml.MarkedYAMLError) -> str:
    """The line to look at and what is wrong there. The parser's own message names the start of the enclosing
    block first (line 29 for a mistake on line 367) and speaks of tokens and block collections."""
    mark = e.problem_mark or e.context_mark
    if mark is None:
        return f'{name}.yaml: {e}'
    lines = text.splitlines()
    shown = lines[mark.line].strip() if mark.line < len(lines) else ''
    hint = next((h for k, h in _YAML_HINTS if k in str(e)), e.problem or str(e))
    return f'{name}.yaml line {mark.line + 1}' + (f' ({shown[:60]!r})' if shown else '') + f': {hint}'


def _trial_run(r: Rules) -> list[str]:
    """Classify two made-up tickets with the rules.

    Validation checks the shapes it knows about; this catches any other value the classifiers
    cannot use (a number for a threshold, a missing key) before the rules are saved or applied.
    """
    import pandas as pd

    from .load import REQUIRED_COLUMNS, normalize
    from .run import analyze
    rows = [{c: '' for c in REQUIRED_COLUMNS} for _ in range(2)]
    for i, row in enumerate(rows):
        row.update({'Number': f'T{i}', 'Created': '2031-01-06 09:00', 'Asset': 'X1 - Laptop',
                    'Short description': 'trial', 'Work notes': 'trial line', 'Close notes': 'resolved'})
    try:
        analyze(normalize(pd.DataFrame(rows)), r)
    except Exception as e:  # noqa: BLE001 - any failure here means the rules cannot be used
        return [f'rules fail on a trial ticket ({type(e).__name__}: {e})']
    return []


def folder_problem(d: Path) -> str | None:
    """Why a path cannot be read as a rules folder, or None when it can."""
    if d.is_dir():
        return None
    return f'rules folder is a file, not a folder: {d}' if d.exists() else f'rules folder not found: {d}'


def load_rules(path: str | Path) -> Rules:
    d = Path(path)
    if problem := folder_problem(d):
        raise RulesError(problem)
    return rules_from_texts(_read_folder(d), source=str(d))


def _read_folder(d: Path) -> dict[str, str]:
    return {n: _read_rule_file(d / f'{n}.yaml') for n in REQUIRED_FILES + OPTIONAL_FILES if (d / f'{n}.yaml').exists()}


def _read_rule_file(path: Path) -> str:
    """Text of one rule or changelog file, refusing what is not a small UTF-8 regular file."""
    # Checked before opening: a FIFO or device named like a rule file would block the read forever.
    if not path.is_file():
        raise RulesError(f'{path.name} is not a regular file')
    if path.stat().st_size > MAX_RULE_BYTES:
        raise RulesError(f'{path.name} is larger than {MAX_RULE_BYTES:,} bytes')
    try:
        return path.read_text(encoding='utf-8')
    except UnicodeDecodeError:
        raise RulesError(f'{path.name} is not UTF-8 text; save it as UTF-8') from None


def set_version(text: str, version: str) -> str:
    # Quoted, or YAML reads 1.10 as the float 1.1 and two versions share a label and a history folder.
    if VERSION_LINE.search(text):
        return VERSION_LINE.sub(f"version: '{version}'", text, count=1)
    return f"version: '{version}'\n{text}"


def _block(lines: list[str], key: str) -> tuple[int, int, str] | None:
    """Where a top-level list sits in a rule file's lines: (key line, end of its items, item indent)."""
    start = next((i for i, line in enumerate(lines) if re.match(rf'{re.escape(key)}\s*:', line)), None)
    if start is None:
        return None
    end = next((j for j in range(start + 1, len(lines)) if re.match(r'[^\s#]', lines[j])), len(lines))
    # Blank and comment lines before the next key belong to it, not to this list.
    while end > start + 1 and (not lines[end - 1].strip() or lines[end - 1].lstrip().startswith('#')):
        end -= 1
    m = next((re.match(r'(\s*)-', line) for line in lines[start + 1:end] if re.match(r'\s*-', line)), None)
    return start, end, m.group(1) if m else '  '


def _flow(item) -> str:
    return yaml.safe_dump(item, default_flow_style=True, sort_keys=False, width=10 ** 9, allow_unicode=True).strip()


def _same_but(text: str, out: str, key: str, items: list) -> bool:
    try:
        before, after = yaml.safe_load(text), yaml.safe_load(out)
    except yaml.YAMLError:
        return False
    return (isinstance(after, dict) and after.get(key) == items
            and {k: v for k, v in after.items() if k != key} == {k: v for k, v in before.items() if k != key})


def replace_list(text: str, key: str, items: list) -> str | None:
    """text with the top-level list `key` rewritten as items, one flow-style line each, and every other line (the
    comments included) left as it was. None when the list cannot be replaced on its own: the caller then dumps
    the whole file."""
    lines = text.splitlines(keepends=True)
    found = _block(lines, key)
    if found is None:
        return None
    start, end, indent = found
    lead = []
    for line in lines[start + 1:end]:
        if line.strip() and not line.lstrip().startswith('#'):
            break
        lead.append(line)
    key_line = lines[start] if lines[start].split('#')[0].strip() == f'{key}:' else f'{key}:\n'
    body = [f'{indent}- {_flow(it)}\n' for it in items]
    out = ''.join(lines[:start] + ([key_line] + lead + body if items else [f'{key}: []\n']) + lines[end:])
    return out if _same_but(text, out, key, items) else None


def comments_in_list(text: str, key: str) -> int:
    """Comment lines among the items of the top-level list `key`, which replace_list cannot keep in place."""
    lines = text.splitlines()
    found = _block(lines, key)
    if found is None:
        return 0
    start, end, _ = found
    first = next((i for i in range(start + 1, end) if lines[i].strip() and not lines[i].lstrip().startswith('#')),
                 end)
    return sum(lines[i].lstrip().startswith('#') for i in range(first, end))


def append_to_list(text: str, key: str, item) -> str | None:
    """text with item added at the end of the top-level list `key`, every other line kept; None when the list
    cannot be found in a form a line can be added to."""
    lines = text.splitlines(keepends=True)
    found = _block(lines, key)
    if found is None:
        return None
    _, end, indent = found
    if lines[end - 1] and not lines[end - 1].endswith('\n'):
        lines[end - 1] += '\n'
    out = ''.join(lines[:end] + [f'{indent}- {_flow(item)}\n'] + lines[end:])
    try:
        current = (yaml.safe_load(text) or {}).get(key) or []
    except (yaml.YAMLError, AttributeError):
        return None
    return out if isinstance(current, list) and _same_but(text, out, key, current + [item]) else None


def insert_subtheme(text: str, theme: str, item: dict) -> str | None:
    """subthemes.yaml text with item added to theme's rules, just before its catch-all rule (one whose pattern
    matches any text, as '.*' does) or last when it has none, and every other line kept. A theme with no rules yet
    gets its own entry at the end of the list. None when the file is not in a form a line can be added to: the
    caller then writes the file out whole."""
    try:
        doc = yaml.safe_load(text) or {}
        subs = doc.get('subthemes')
        current = list(subs.get(theme) or []) if isinstance(subs, dict) else None
    except (yaml.YAMLError, AttributeError, TypeError):
        return None
    if current is None:
        return None
    lines = text.splitlines(keepends=True)
    found = _block(lines, 'subthemes')
    if found is None:
        return None
    start, end, _ = found

    def catches_all(it) -> bool:
        try:
            return isinstance(it, dict) and re.compile(str(it.get('pattern'))).search('') is not None
        except re.error:
            return False
    pos = next((k for k, it in enumerate(current) if catches_all(it)), len(current))
    want = dict(doc, subthemes=dict(subs, **{theme: current[:pos] + [item] + current[pos:]}))

    def checked(out: str) -> str | None:
        try:
            return out if yaml.safe_load(out) == want else None
        except yaml.YAMLError:
            return None

    def put(at: int, new: str) -> str | None:
        head = lines[:at]
        if head and not head[-1].endswith('\n'):
            head[-1] += '\n'
        return checked(''.join(head + [new] + lines[at:]))

    keys = []
    for i in range(start + 1, end):
        line = lines[i]
        if not line.strip() or line.lstrip().startswith(('#', '-')):
            continue
        try:
            one = yaml.safe_load(line)
        except yaml.YAMLError:
            continue
        if isinstance(one, dict) and len(one) == 1:
            keys.append((i, len(line) - len(line.lstrip()), *next(iter(one.items()))))
    if not keys:
        return None
    mine = next((k for k in keys if k[2] == theme), None)
    if mine is None:
        # A theme with no rules yet: a new entry after the last theme's, as the others are indented.
        if theme in subs:
            return None
        key_lines = yaml.safe_dump({theme: None}, sort_keys=False, width=10 ** 9, allow_unicode=True)
        key = key_lines.split('\n')[0].removesuffix(' null')
        pad = ' ' * keys[0][1]
        return put(end, f'{pad}{key}\n{pad}  - {_flow(item)}\n')
    i, pad, _, value = mine
    if isinstance(value, list):
        # A list written on the theme's own line ("Backup: [{name: Backup, pattern: '.*'}]") becomes one item a
        # line, as the longer lists are written: two or more rules on one line are hard to read and to reorder.
        m = re.match(r'(.*?:)\s*\[', lines[i])
        if not m:
            return None
        new = [f'{" " * pad}  - {_flow(it)}\n' for it in want['subthemes'][theme]]
        return checked(''.join(lines[:i] + [f'{m.group(1)}\n'] + new + lines[i + 1:]))
    items, j = [], i + 1
    while j < end:
        line = lines[j]
        if line.strip() and not line.lstrip().startswith('#'):
            if len(line) - len(line.lstrip()) <= pad and not line.lstrip().startswith('-'):
                break
            if line.lstrip().startswith('-'):
                items.append(j)
        j += 1
    if len(items) != len(current):
        return None
    if not items:
        return put(i + 1, f'{" " * pad}  - {_flow(item)}\n')
    indent = re.match(r'\s*', lines[items[0]]).group()
    # Before the catch-all rule's line, or after the last item's (j stopped at the next theme's key).
    at = items[pos] if pos < len(items) else items[-1] + 1
    return put(at, f'{indent}- {_flow(item)}\n')


def save_rules(texts: dict[str, str], dest: str | Path, new_version: str, note: str = '',
               author: str | None = None, base_version: str | None = None) -> Rules:
    """Write a new rule version into dest.

    The previous files move to dest/history/<old version>/ and an entry goes into
    dest/changelog.yaml, so every saved version can be restored and attributed.
    base_version is the version the draft was edited from; a save refuses when the folder has moved on since,
    so one session cannot silently undo another's save.
    """
    dest = Path(dest)
    new_version = new_version.strip()
    if not VERSION_RE.fullmatch(new_version):
        raise RulesError(f'version {new_version!r}: {VERSION_HELP}')
    stamped = {n: set_version(t, new_version) for n, t in texts.items()}
    new_rules = rules_from_texts(stamped, source=str(dest))
    # Read before anything is written: a changelog that cannot take the entry must not leave the folder saved
    # at a version the log never mentions.
    log_path = dest / 'changelog.yaml'
    old_log = _read_rule_file(log_path) if log_path.exists() else None
    try:
        log = (yaml.safe_load(old_log) if old_log is not None else None) or []
    except (yaml.YAMLError, RecursionError) as e:
        raise RulesError(f'changelog.yaml cannot be read ({e}); fix or move it first') from None
    if not isinstance(log, list):
        raise RulesError('changelog.yaml is not a list of entries; fix or move it first')
    old_version = None
    if (dest / 'themes.yaml').exists():
        try:
            current = yaml.safe_load(_read_rule_file(dest / 'themes.yaml'))
        except (yaml.YAMLError, RecursionError) as e:
            raise RulesError(f'themes.yaml in the rules folder cannot be read ({e}); fix or move it first') from None
        if not isinstance(current, dict):
            raise RulesError('themes.yaml in the rules folder is not a mapping of settings; fix or move it first')
        old_version = str(current.get('version'))
        if not VERSION_RE.fullmatch(old_version):
            raise RulesError(f'current version {old_version!r} cannot name a history folder; fix themes.yaml first')
        if base_version is not None and old_version != str(base_version):
            raise RulesError(f'the rules folder is now at version {old_version}, saved since this draft started from '
                             f'{base_version}; load the folder again (Load data, Rules) and reapply the change')
        # Compared without case: on macOS and Windows "A" and "a" are one history folder, and archiving into it
        # would overwrite the other version's files.
        if old_version.casefold() == new_version.casefold():
            raise RulesError(f'version {new_version} is already the current version; pick a new one')
        taken = {v.casefold(): v for v in history_versions(dest)}
        if new_version.casefold() in taken:
            raise RulesError(f'version {taken[new_version.casefold()]} already exists in history; pick a new one')
        if (dest / 'history' / old_version).exists():
            raise RulesError(f'history already holds a version named {old_version}; rename the current version in '
                             'themes.yaml, or move that history folder, before saving')
    log.append({'version': new_version, 'previous': old_version, 'author': author or getpass.getuser(),
                'saved': dt.datetime.now().isoformat(timespec='seconds'), 'note': note})
    files = {f'{n}.yaml': t for n, t in stamped.items()}
    files['changelog.yaml'] = yaml.safe_dump(log, sort_keys=False, allow_unicode=True)
    # An optional file left out of the draft would keep the old version and fail the next load.
    drop = [f'{n}.yaml' for n in OPTIONAL_FILES if n not in stamped]
    for name in files:
        _check_link(dest, dest / name)
    # The files as they were, for a rollback: the history folder when there is a version to file them under,
    # otherwise a scratch folder removed afterwards.
    archive = dest / 'history' / old_version if old_version else None
    backup, made_archive, temps, changed = None, False, [], []
    try:
        if archive:
            archive.mkdir(parents=True)
            made_archive, backup = True, archive
        elif any((dest / f'{n}.yaml').exists() for n in REQUIRED_FILES + OPTIONAL_FILES):
            backup = Path(tempfile.mkdtemp(dir=dest, prefix='.save-backup-'))
        if backup:
            for n in REQUIRED_FILES + OPTIONAL_FILES:
                if (dest / f'{n}.yaml').exists():
                    shutil.copy2(dest / f'{n}.yaml', backup / f'{n}.yaml')
        dest.mkdir(parents=True, exist_ok=True)
        # Every file is written in full before any is replaced, so a full disk or a read-only file stops the
        # save with the folder still at the old version.
        for name, text in files.items():
            target = _write_target(dest / name)
            fd, tmp = tempfile.mkstemp(dir=target.parent, prefix=f'.{target.name}.', suffix='.tmp')
            temps.append((Path(tmp), target, name))
            with os.fdopen(fd, 'w', encoding='utf-8') as f:
                f.write(text)
            # mkstemp makes the file 0600; a rules folder shared with other accounts must stay readable to them.
            os.chmod(tmp, _mode_for(target))
        for tmp, target, name in temps:
            os.replace(tmp, target)
            changed.append(name)
        for name in drop:
            if (dest / name).exists():
                (dest / name).unlink()
                changed.append(name)
    except OSError as e:
        for tmp, _, _ in temps:
            tmp.unlink(missing_ok=True)
        failed = _restore(dest, backup, changed, old_log, remove_backup=made_archive or bool(backup and not archive))
        if failed:
            # The archive holds the old rule files; the old changelog was only kept in memory.
            rule_files = [n for n in failed if n != 'changelog.yaml']
            kept = f' (copies of the old ones are in {backup})' if backup else ''
            left = '; '.join(([f'{", ".join(rule_files)} could not be put back{kept}'] if rule_files else [])
                             + ([f'changelog.yaml could not be put back and lists version {new_version}, which was '
                                 'not saved'] if 'changelog.yaml' in failed else []))
        else:
            left = f'it is still at version {old_version}' if old_version else 'nothing was changed'
        raise RulesError(f'could not write the rules folder ({e.strerror or e}); {left}') from None
    if backup and not archive:
        shutil.rmtree(backup, ignore_errors=True)
    return new_rules


def _check_link(dest: Path, path: Path) -> None:
    """Refuse to write through a link that would change another folder's rules or an archived version."""
    if not path.is_symlink():
        return
    target = path.resolve()
    # Compared by file identity: on macOS "History/" is "history/", which a path comparison would miss.
    in_history = _under(target, dest / 'history')
    if in_history or not _under(target, dest):
        where = 'an archived version' if in_history else 'a file outside this folder'
        raise RulesError(f'{path.name} is a link to {where} ({target}); saving would change it there too. '
                         'Replace the link with a copy of the file, then save again')


def _under(path: Path, folder: Path) -> bool:
    for parent in path.parents:
        try:
            if os.path.samefile(parent, folder):
                return True
        except OSError:
            continue
    return False


def _write_target(path: Path) -> Path:
    # A rule file linked to another file in the same folder is updated where it points; _check_link refuses
    # links that leave the folder or reach into history.
    return path.resolve() if path.is_symlink() else path


def _mode_for(path: Path) -> int:
    try:
        return path.stat().st_mode & 0o777
    except FileNotFoundError:
        # Not read from the umask: os.umask is process-wide and the app serves several sessions on threads.
        return 0o644


def _restore(dest: Path, backup: Path | None, changed: list[str], old_log: str | None, remove_backup) -> list[str]:
    """Undo a failed save: only the files it replaced or removed, from the copies taken before them. Returns the
    names it could not put back."""
    failed = []
    for name in changed:
        live = _write_target(dest / name)
        try:
            if name == 'changelog.yaml':
                if old_log is None:
                    live.unlink(missing_ok=True)
                else:
                    live.write_text(old_log, encoding='utf-8')
                continue
            # The backup is complete before any file changes; a name it lacks was new in this save.
            saved = backup / name if backup else None
            if saved and saved.exists():
                shutil.copy2(saved, live)
            else:
                live.unlink(missing_ok=True)
        except OSError:
            failed.append(name)
    # Only a folder this save made: a history folder that already existed belongs to another save. Kept when a
    # rule file could not be put back, since it then holds the only copy of the old one; the old changelog was
    # never in it, and a history folder left at the current version would refuse the next save.
    if remove_backup and backup and backup.exists() and not [n for n in failed if n != 'changelog.yaml']:
        shutil.rmtree(backup, ignore_errors=True)
    return failed


def history_texts(dest: str | Path, version: str) -> dict[str, str]:
    """Rule file texts of an archived version, for loading back into a draft."""
    return _read_folder(Path(dest) / 'history' / version)


def history_notes(dest: str | Path) -> dict[str, tuple[str, str]]:
    """Version -> (date saved, note) from the rules folder's changelog.yaml; empty when it cannot be read."""
    try:
        log = yaml.safe_load(_read_rule_file(Path(dest) / 'changelog.yaml')) or []
    except (OSError, yaml.YAMLError, RecursionError):
        return {}
    return {str(e['version']): (str(e.get('saved') or '')[:10], ' '.join(str(e.get('note') or '').split()))
            for e in log if isinstance(e, dict) and 'version' in e} if isinstance(log, list) else {}


def history_versions(dest: str | Path) -> list[str]:
    h = Path(dest) / 'history'
    # Numbers compare as numbers, so example-10 lists after example-9. isdecimal, not isdigit: re.split leaves
    # a superscript digit such as ² in a text piece, and isdigit accepts it but int() does not.
    def key(name):
        return [(0, int(t), '') if t.isdecimal() else (1, 0, t) for t in re.split(r'(\d+)', name)]
    return sorted((p.name for p in h.iterdir() if p.is_dir()), key=key) if h.exists() else []
