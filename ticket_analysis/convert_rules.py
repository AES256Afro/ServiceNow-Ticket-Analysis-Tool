"""Convert a rule folder from the onsite tool's schema to this tool's.

The onsite schema is the one the onsite ticket tool and the Ticket Tool Source kit use: a `themes` list with
keys, a `tags` list, `subthemes` keyed by theme key, and a `platform` mapping. Both its older form (platform by
model prefix only) and the kit's form (prefixes, model pattern, categories, description pattern) are read.

Writes themes.yaml, tags.yaml, subthemes.yaml and releases.yaml in this tool's schema, plus CONVERSION_NOTES.md,
which lists every field that could not be carried over and every place where the two pipelines still behave
differently.

Rule files can hold wording close to ticket text: converting an organization's rules is an onsite step, and the
converted rules stay onsite.
"""
from __future__ import annotations

import datetime as dt
import os
import re
from pathlib import Path

import yaml

from .pipeline.rules import (DEFAULT_TAG_FIELDS, OPTIONAL_FILES, REQUIRED_FILES, TEXT_FIELDS, VERSION_HELP,
                             VERSION_RE, RulesError, _read_rule_file, folder_problem, load_rules)
from .pipeline.subthemes import DESCRIPTION_CHARS

# '^.*$' is not here: without a multiline flag it misses text with a line break, and the sub-theme text can have one.
CATCH_ALL = {'.*', '.+', '(?s).*', '^.*'}
DEFAULT_DEVICE_PATTERN = r'Type of Device \(iPad \| iPhone \| Android\):\s*(\w+)'
FLAGS = re.compile(r'^\(\?([aiLmsux]+)\)')
NOTES_FILE = 'CONVERSION_NOTES.md'
COMMAND = 'python -m ticket_analysis convert-rules'


class ConversionError(RulesError):
    """Source rules that cannot be converted, or an output folder that cannot be written."""


def ci(pattern: str) -> str:
    """Case-insensitive version of a pattern. The onsite tool lowercases text (themes, sub-themes) or matches
    with case=False (tags); this tool matches text as written, so the flag has to be in the pattern."""
    m = FLAGS.match(pattern)
    if m:
        return pattern if 'i' in m.group(1) else f'(?{m.group(1)}i)' + pattern[m.end():]
    return '(?i)' + pattern


def upper_literal(pattern: str) -> bool:
    """True when a pattern has an upper-case letter outside escapes. Onsite theme and sub-theme text is lowercased,
    so such a letter never matched there; with the case-insensitive flag it starts to match."""
    return bool(re.search(r'[A-Z]', re.sub(r'\\.', '', FLAGS.sub('', pattern))))


def as_list(where: str, value) -> list:
    """A list setting, with a missing one read as empty. A single string is refused: read as a list it would be
    taken one character at a time, and every character would become a prefix, category or pattern."""
    if value is None:
        return []
    if not isinstance(value, list):
        raise ConversionError(f'{where} must be a list, not {type(value).__name__}: {value!r}')
    return value


def unique(where: str, names) -> None:
    """Refuse a repeated name. This tool keys these by name, so a second entry would silently replace the first."""
    seen = set()
    for n in names:
        if n in seen:
            raise ConversionError(f'{where}: {n!r} appears more than once; merge the entries or rename one')
        seen.add(n)


def strip_leading(pattern: str) -> str:
    """Remove a leading global flag group and a leading ^, to embed a pattern inside a larger one."""
    p = FLAGS.sub('', pattern)
    return p[1:] if p.startswith('^') else p


class Notes:
    def __init__(self):
        self.dropped, self.behavior, self.warnings, self.mapped = [], [], [], []

    def text(self, src_version: str, version: str, src: Path) -> str:
        def block(title, items, empty='None.'):
            body = '\n'.join(f'- {i}' for i in items) if items else empty
            return f'## {title}\n\n{body}\n'
        return (f'# Rule conversion notes\n\nSource: onsite schema, version `{src_version}` ({src.name}/).\n'
                f'Output: this tool\'s schema, version `{version}`. '
                f'Converted {dt.date.today().isoformat()} by `{COMMAND}`.\n\n'
                + block('What was mapped', self.mapped)
                + '\n' + block('Not carried over (this tool has no place for it)', self.dropped)
                + '\n' + block('Where the two pipelines behave differently', self.behavior)
                + '\n' + block('Warnings about these rules', self.warnings))


def read_mapping(f: Path) -> dict:
    try:
        doc = yaml.safe_load(_read_rule_file(f))
    except (yaml.YAMLError, RecursionError) as e:
        raise ConversionError(f'{f.name} cannot be read as YAML ({type(e).__name__})') from None
    if not isinstance(doc, dict):
        raise ConversionError(f'{f.name} is not a mapping of settings')
    return doc


class _TextLoader(yaml.SafeLoader):
    """SafeLoader that keeps plain scalars as text (2.10 stays 2.10) and still applies << merge keys, which
    BaseLoader ignores."""


_TextLoader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag == 'tag:yaml.org,2002:merge']
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()}


def version_as_written(path: Path) -> str:
    """The version line's value as text, on one line. Read as YAML it would be a number for 2.10, which becomes
    2.1. Called after the file has been read with read_mapping, so it is known to parse."""
    value = yaml.load(_read_rule_file(path), Loader=_TextLoader).get('version')
    return '' if value is None else ' '.join(str(value).split())


def load(src: Path) -> dict:
    if problem := folder_problem(src):
        raise ConversionError(problem)
    docs = {}
    for name in REQUIRED_FILES:
        f = src / f'{name}.yaml'
        if not f.exists():
            raise ConversionError(f'missing {f}')
        docs[name] = read_mapping(f)
    if not isinstance(docs['themes'].get('themes'), list):
        raise ConversionError('themes.yaml has no `themes` list: this does not look like the onsite schema '
                              '(rules already in this tool\'s schema need no conversion)')
    return docs


def convert(docs: dict, version: str, notes: Notes) -> dict[str, dict]:
    try:
        return _convert(docs, version, notes)
    except ConversionError:
        raise  # already says what is wrong (it is a ValueError too)
    except (KeyError, TypeError, AttributeError, ValueError) as e:
        # A missing key or a list where a mapping belongs: say so instead of crashing with a traceback.
        raise ConversionError(f'the source rules do not have the onsite shape ({type(e).__name__}: {e})') from None


def _convert(docs: dict, version: str, notes: Notes) -> dict[str, dict]:
    th, tg, st, rl = docs['themes'], docs['tags'], docs['subthemes'], docs['releases']
    unique('themes.yaml themes key', [t['key'] for t in th['themes']])
    unique('themes.yaml themes name', [t['name'] for t in th['themes']])
    name = {t['key']: t['name'] for t in th['themes']}

    def theme_name(key):
        if key not in name:
            raise ConversionError(f'theme key {key!r} is used but not defined in themes.yaml')
        return name[key]

    plat = th.get('platform') or {}
    platform_keys = {plat.get('mobile_theme'), plat.get('windows_theme')}
    mobile_name, windows_name = (name.get(plat.get(f'{k}_theme')) for k in ('mobile', 'windows'))
    fallback = th['fallback_theme']
    generic = ['' if g is None else str(g)
               for g in as_list('themes.yaml generic_categories', th.get('generic_categories'))]
    generic_keys = {g.strip() for g in generic}

    # Platform: mobile first, then Windows, as onsite.
    platform = []
    for kind in ('mobile', 'windows'):
        entry = {'platform': kind}
        prefixes = as_list(f'themes.yaml platform.{kind}_model_prefixes', plat.get(f'{kind}_model_prefixes'))
        model_pat = plat.get(f'{kind}_model_pattern')
        pre = '|'.join(re.escape(p) for p in prefixes)
        if model_pat and pre:
            entry['model_pattern'] = f'{model_pat}|(?-i:^(?:{pre}))'   # prefixes stay case-sensitive, as onsite
        elif model_pat:
            entry['model_pattern'] = model_pat
        elif pre:
            entry['model_pattern'] = f'^(?:{pre})'
        # Onsite, a Category 3 value listed under the mobile or Windows theme sends the ticket to that theme, and
        # the theme decides the platform. Here the platform rule carries those categories itself. Generic
        # categories are skipped, as the onsite category map skips them.
        theme_cats = [c for t in th['themes'] if t['key'] == plat.get(f'{kind}_theme')
                      for c in as_list(f'themes.yaml {t["key"]} categories', t.get('categories'))
                      if str(c).strip() not in generic_keys]
        cats = list(dict.fromkeys(as_list(f'themes.yaml platform.{kind}_categories', plat.get(f'{kind}_categories'))
                                  + theme_cats))
        if cats:
            entry['categories'] = cats
        if plat.get(f'{kind}_description_pattern'):
            entry['description_pattern'] = plat[f'{kind}_description_pattern']
        if len(entry) == 1:
            notes.warnings.append(f'No {kind} detection rule in the source; every ticket that is not mobile or '
                                  f'Windows by another rule is macOS.')
        platform.append(entry)
    notes.mapped.append('Platform: model prefixes, model pattern, categories and description pattern, mobile first, '
                        'then Windows. Prefixes become an anchored, case-sensitive part of `model_pattern`.')
    gone = [k for k in ('mobile_basis', 'windows_basis', 'mobile_platform_label', 'windows_platform_label',
                        'android_model_pattern', 'android_description_pattern') if k in plat]
    if gone:
        notes.dropped.append(f'`themes.yaml platform` keys {", ".join(gone)}: this tool uses fixed platform names '
                             f'and finds Android from the device line and the model.')
    if 'escalation' in th:
        notes.dropped.append('`themes.yaml escalation`: this tool reads escalation from the "Time to first '
                             'escalation" column, not from the assignment group.')

    cats_seen = {}
    category_map = {}
    for t in th['themes']:
        if t['key'] not in platform_keys and t.get('out_of_scope'):
            notes.warnings.append(f'Theme {t["name"]!r} is out of scope onsite. Here only the mobile and Windows '
                                  'themes leave the Mac analysis, so its tickets count as Mac tickets under this '
                                  'theme on every screen and in every export. To keep them out, name the mobile or '
                                  'Windows theme in its place in category_map and keyword_rules of the converted '
                                  'themes.yaml.')
        cats = list(dict.fromkeys(as_list(f'themes.yaml {t["key"]} categories', t.get('categories'))))
        for c in cats:
            # Keyed as both classifiers read Category 3: 365 and '365' are one category.
            k = str(c).strip()
            # Neither tool sends a generic category through the category map.
            if k in generic_keys:
                continue
            first = cats_seen.get(k)
            if first is None or first == t['name']:
                cats_seen[k] = t['name']
                continue
            # Onsite the later theme wins. Here the mobile platform rule runs first, then the Windows one, then
            # the category map, where the first theme listed wins.
            here = next((n for n in (mobile_name, windows_name) if n in (first, t['name'])), first)
            if here != t['name']:
                notes.warnings.append(f'Category {c!r} is listed under both {first!r} and {t["name"]!r}. '
                                      f'Onsite the later theme wins; here {here!r} does.')
            cats_seen[k] = here
        # The platform themes' categories went to the platform rules above.
        if t['key'] in platform_keys or not cats:
            continue
        category_map[t['name']] = cats

    keyword_rules = []
    for kr in as_list('themes.yaml keyword_rules', th['keyword_rules']):
        if upper_literal(kr['pattern']):
            notes.warnings.append(f'Keyword pattern for {theme_name(kr["theme"])!r} has an upper-case letter. It never '
                                  f'matched onsite (text is lowercased) but matches here: {kr["pattern"]!r}')
        keyword_rules.append({'theme': theme_name(kr['theme']), 'pattern': ci(kr['pattern'])})
    notes.mapped.append('Themes: the categories of the mobile and Windows themes become platform categories. '
                        'Every other theme\'s `categories` become `category_map`, the fallback theme\'s included, '
                        'keyword rules keep their order with theme keys replaced by names, `fallback_theme` '
                        'becomes `unclassified_theme`, and the mobile and Windows themes become `platform_theme`. '
                        'Patterns get a case-insensitive flag, because onsite matches lowercased text. A keyword '
                        'rule that names the mobile or Windows theme moves the ticket to that platform, as onsite.')

    groups = [t['name'] for t in th['themes'] if t.get('identity_cluster')]
    tr = tg.get('template_removal') or {}
    drops = ([re.escape(s) for s in as_list('tags.yaml template_removal.always_drop_substrings',
                                          tr.get('always_drop_substrings'))]
             + as_list('tags.yaml template_removal.always_drop_patterns', tr.get('always_drop_patterns')))
    keep_close = bool(tr.get('keep_close_notes'))
    themes_out = {
        'version': version,
        'platform': platform,
        'platform_theme': {'mobile': theme_name(plat['mobile_theme']), 'windows': theme_name(plat['windows_theme'])},
        'category_map': category_map,
        'generic_categories': generic,
        'ignore_patterns': [th['boilerplate_pattern']] if th.get('boilerplate_pattern') else [],
        'keyword_rules': keyword_rules,
        'unclassified_theme': theme_name(fallback),
        'template_cleaning': {
            # Onsite cleans every text field before tagging, apart from close notes under keep_close_notes.
            'applies_to': [f for f in TEXT_FIELDS if not (keep_close and f == 'Close notes')],
            'min_repeat_tickets': int(tr.get('min_tickets', 25)),
            # Onsite drops lines longer than min_length; this tool drops lines at least min_length long.
            'min_length': int(tr.get('min_length', 40)) + 1,
            'always_drop_patterns': drops,
        },
    }
    if groups:
        themes_out['theme_groups'] = {'Identity cluster': groups}
        notes.mapped.append('`identity_cluster` becomes the theme group `Identity cluster` in themes.yaml '
                            '`theme_groups`: Overview, Focus and the exports give its total.')
    if th.get('boilerplate_pattern'):
        notes.mapped.append('`boilerplate_pattern` becomes the only entry in `ignore_patterns`.')
    notes.mapped.append('Template removal moves to `themes.yaml template_cleaning`. Substrings become escaped '
                        'patterns, `min_length` gains 1 because onsite drops lines longer than it, and '
                        '`applies_to` lists every text field'
                        + (' except close notes (`keep_close_notes: true`).' if keep_close else ', close notes '
                           'included, because the source has no `keep_close_notes: true`.'))

    # Close notes and the note fields first: a tag's evidence is its first match, and the resolution says more
    # than the request.
    tag_fields = [*DEFAULT_TAG_FIELDS, *(f for f in TEXT_FIELDS if f not in DEFAULT_TAG_FIELDS)]
    tag_list = as_list('tags.yaml tags', tg['tags'])
    unique('tags.yaml tags name', [t['name'] for t in tag_list])
    tags_out = {'version': version, 'tag_fields': tag_fields,
                'tags': {t['name']: ci(t['pattern']) for t in tag_list}}
    tc = st.get('thin_close')
    if tc:
        pre = strip_leading(tc['prefix_pattern'])
        tags_out['low_information_pattern'] = (f'^(?s:.{{0,{int(tc["max_length"]) - 1}}})$'
                                               f'|^(?=(?i:{pre}))(?s:.{{0,{int(tc["prefix_max_length"]) - 1}}})$')
        notes.mapped.append('`subthemes.yaml thin_close` becomes `tags.yaml low_information_pattern`, with the same '
                            'lengths and prefix.')
    notes.mapped.append('Tags: the list becomes a mapping of name to pattern, with a case-insensitive flag, because '
                        'onsite matches tags with case=False. `tag_fields` lists every text field, as onsite tags '
                        'read the short description, description, close notes, work notes and comments.')

    desc = plat.get('mobile_description_pattern')
    device = (desc + r':\s*(\w+)') if desc else DEFAULT_DEVICE_PATTERN
    if not desc:
        notes.mapped.append('No mobile description pattern in the source, so `device_pattern` uses this tool\'s '
                            'default for the "Type of Device" line.')
    default_sub = st.get('default_subtheme', 'Other')
    subs = {}
    blocks = as_list('subthemes.yaml themes', st['themes'])
    unique('subthemes.yaml themes theme', [b['theme'] for b in blocks])
    for block in blocks:
        rules = []
        for r in as_list(f'subthemes.yaml {block["theme"]} rules', block['rules']):
            if upper_literal(r['pattern']):
                notes.warnings.append(f'Sub-theme pattern {r["name"]!r} has an upper-case letter. It never matched '
                                      f'onsite but matches here: {r["pattern"]!r}')
            rules.append({'name': r['name'], 'pattern': ci(r['pattern'])})
        if not block['rules'] or block['rules'][-1]['pattern'].strip() not in CATCH_ALL:
            rules.append({'name': default_sub, 'pattern': '.*'})
        subs[theme_name(block['theme'])] = rules
    subthemes_out = {'version': version, 'device_pattern': device, 'subthemes': subs}
    notes.mapped.append(f'Sub-themes: keyed by theme name, same order. Where a theme has no catch-all rule, '
                        f'`default_subtheme` ({default_sub!r}) is added as a last `.*` rule, as onsite.')
    if int(st.get('description_chars', DESCRIPTION_CHARS)) != DESCRIPTION_CHARS:
        notes.behavior.append(f'Sub-themes read the first {st["description_chars"]} characters of the description '
                              f'onsite; this tool always reads {DESCRIPTION_CHARS}.')
    if 'kb_title_pattern' in st:
        notes.dropped.append('`subthemes.yaml kb_title_pattern`: this tool finds knowledge articles with a fixed '
                             'pattern ("Knowledge article KB... title").')

    defaults = rl.get('defaults') or {}
    releases = []
    for r in as_list('releases.yaml releases', rl.get('releases')):
        e = {'name': r['name'], 'start': r['start'],
             'rollout_business_days': int(r.get('rollout_business_days') or defaults.get('rollout_business_days') or 8)}
        for k in ('kb', 'note'):
            if r.get(k):
                e[k] = r[k]
        releases.append(e)
    releases_out = {'version': version, 'releases': releases,
                    'update_sensitive_themes': [
                        theme_name(k) for k in as_list('releases.yaml update_sensitive_themes',
                                                       rl.get('update_sensitive_themes'))]}
    notes.mapped.append('Releases: name, start and rollout length (the default length where a release has none). '
                        '`kb` and `note` are kept as extra keys, which nothing reads yet.')
    if defaults:
        notes.dropped.append(f'`releases.yaml defaults` ({", ".join(sorted(defaults))}): this tool sets the focus '
                             f'release, baseline and comparison window on screen.')
    if any('short_name' in r for r in rl.get('releases') or []):
        notes.dropped.append('`releases.yaml releases[].short_name`.')
    notes.dropped.append('`description` texts in every file.')
    notes.mapped.append('No `mobile.yaml` is written, because the onsite schema has no mobile rules. Mobile tickets '
                        'still get the mobile platform theme; add a mobile.yaml to split them further.')

    notes.behavior += [
        'Low-information close notes: onsite flags them whether or not a tag matched; this tool flags only '
        'untagged ones.',
        '`ignore_patterns` (the boilerplate) is removed from the short description and the sub-theme text here. '
        'Onsite removes it only from the long text used for keywords and tags.',
        'Sub-theme of a theme with no sub-theme rules: blank onsite, "Unspecified" here. `check --expected` '
        'reads a blank sub-theme name in the reference counts as "Unspecified".',
        'Android: onsite marks a ticket Android from the model alone; this tool uses the device line and the '
        'model, and only for tickets already on the mobile platform.',
    ]
    return {'themes': themes_out, 'tags': tags_out, 'subthemes': subthemes_out, 'releases': releases_out}


def dump(doc: dict, header: str) -> str:
    return header + yaml.safe_dump(doc, sort_keys=False, allow_unicode=True, width=200)


def check_destination(src: Path, dst: Path, version: str, overwrite: bool) -> None:
    """Refuse a --to folder the converted files must not go into. Only the last refusal is one --overwrite clears,
    so the advice to pass it is never followed by a refusal it cannot help with."""
    if dst.is_symlink() and not dst.exists():
        raise ConversionError(f'--to is a link to a folder that does not exist: {dst} -> {os.readlink(dst)}')
    if dst.exists() and not dst.is_dir():
        raise ConversionError(f'--to must be a folder: {dst}')
    # samefile, not equal paths: on a case-insensitive disk "kit" and "KIT" are one folder.
    if dst.exists() and os.path.samefile(dst, src):
        raise ConversionError('--to must be a different folder from --from')
    if (dst / 'changelog.yaml').exists() or (dst / 'history').exists():
        raise ConversionError(f'{dst} holds rules saved from the app (changelog.yaml or history/); converting over '
                              'them would discard the current version without archiving it. Pick a new folder')
    names = [f'{n}.yaml' for n in REQUIRED_FILES] + [NOTES_FILE]
    links = [n for n in names if (dst / n).is_symlink()]
    if links:
        raise ConversionError(f'{dst / links[0]} is a link to {(dst / links[0]).resolve()}; the converted file '
                              'would be written there. Remove the link, or pick a new folder')
    stale = []
    for n in OPTIONAL_FILES:
        f = dst / f'{n}.yaml'
        if not (f.exists() or f.is_symlink()):
            continue
        try:
            # Compared as the rule check reads it (2.10 unquoted is 2.1), shown as written.
            read = str(read_mapping(f).get('version'))
            if read != version:
                written = version_as_written(f)
                if not written:
                    shown = 'no version'
                elif written == version:
                    shown = f'version {written} unquoted, read as {read}'
                else:
                    shown = f'version {written}'
                stale.append(f'{f.name} ({shown})')
        except RulesError as e:
            raise ConversionError(f'--to {dst}: {e}') from None
    if stale:
        raise ConversionError(f'{dst} holds {", ".join(stale)}; a rule file at another version stops the folder '
                              f'loading with the converted files (version {version}). Move each one out or give it '
                              f"the line version: '{version}' (quoted), or pick a new folder")
    taken = [n for n in names if (dst / n).exists()]
    if taken and not overwrite:
        raise ConversionError(f'{dst} already holds {", ".join(taken)}; pick a new folder or pass --overwrite')


def convert_folder(src: str | Path, dst: str | Path, version: str | None = None,
                   overwrite: bool = False) -> tuple[Notes, str]:
    """Convert the rules in src and write them, with the notes, into dst. Returns the notes and the new version.

    The folder is loaded with this tool's own rule check after the files are written, so a set it would refuse
    to load is reported here and can still be opened and fixed.
    """
    src, dst = Path(src), Path(dst)
    docs = load(src)
    src_version = version_as_written(src / 'themes.yaml')
    if not src_version and not version:
        raise ConversionError(f'themes.yaml in {src} has no version; pass --version')
    # The characters the rule check accepts, starting with one it accepts first.
    version = version or re.sub(r'^\W+', '', re.sub(r'[^\w.-]', '-', f'{src_version}-repo'))
    if not VERSION_RE.fullmatch(version):
        raise ConversionError(f'version {version!r}: {VERSION_HELP}')
    notes = Notes()
    out = convert(docs, version, notes)
    check_destination(src, dst, version, overwrite)
    src_version = src_version or '(none)'
    header = f'# Converted from onsite rules version {src_version} by `{COMMAND}`. See {NOTES_FILE}.\n'
    texts = {n: dump(doc, header) for n, doc in out.items()}
    dst.mkdir(parents=True, exist_ok=True)
    for n, text in texts.items():
        (dst / f'{n}.yaml').write_text(text, encoding='utf-8')
    (dst / NOTES_FILE).write_text(notes.text(src_version, version, src), encoding='utf-8')
    try:
        load_rules(dst)
    except RulesError as e:
        raise ConversionError(f'the converted rules in {dst} do not pass the rule check; fix the rule in the source '
                              f'rules in {src} and convert again (an edit to the files in {dst} is lost when the '
                              f'source is converted again):\n{e}') from None
    return notes, version
