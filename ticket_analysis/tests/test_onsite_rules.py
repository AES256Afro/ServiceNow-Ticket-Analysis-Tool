"""Rules from the onsite tool: conversion, the parity settings it needs, and the check against pinned counts.

fixtures/source_kit holds the Ticket Tool Source kit's example rules in the onsite schema and the counts the
kit's own pipeline produces from them on the seed-7 synthetic export, which has the same rows as the bundled one.
"""
import json
import re
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml

from ticket_analysis.__main__ import main
from ticket_analysis.acceptance import CheckInputError, compare_counts, pinned_counts
from ticket_analysis.convert_rules import NOTES_FILE, ConversionError, convert_folder
from ticket_analysis.pipeline.load import REQUIRED_COLUMNS, normalize
from ticket_analysis.pipeline.rules import (TEXT_FIELDS, RulesError, load_rules, rules_from_texts, save_rules,
                                            set_version)
from ticket_analysis.pipeline.run import analyze

from .conftest import APP_TIMEOUT, EXPECTED, RULES_EXAMPLE, app_screen, classify_one

KIT = Path(__file__).parent / 'fixtures' / 'source_kit'
KIT_RULES = KIT / 'rules'
KIT_EXPECTED = KIT / 'synthetic_expected.json'
MOBILE = 'iOS / iPadOS / Android mobile (out of scope)'
WINDOWS = 'Windows / PC (out of scope)'


@pytest.fixture(scope='module')
def converted(tmp_path_factory):
    out = tmp_path_factory.mktemp('converted') / 'rules'
    notes, version = convert_folder(KIT_RULES, out)
    return out, notes, version


@pytest.fixture(scope='module')
def kit_analyzed(converted, raw):
    return analyze(raw, load_rules(converted[0]))


@pytest.fixture(scope='module')
def kit_run(kit_analyzed):
    return kit_analyzed[0]


def source_copy(tmp_path, edit) -> Path:
    """The kit's source rules with one file's parsed content changed by edit(docs)."""
    src = tmp_path / 'source'
    shutil.copytree(KIT_RULES, src)
    docs = {p.stem: yaml.safe_load(p.read_text()) for p in src.glob('*.yaml')}
    edit(docs)
    for name, doc in docs.items():
        (src / f'{name}.yaml').write_text(yaml.safe_dump(doc, sort_keys=False))
    return src


def tickets(rows: list[dict]) -> pd.DataFrame:
    base = {c: '' for c in REQUIRED_COLUMNS}
    base.update({'Created': '2031-03-03 09:00', 'Asset': 'X1 - MacBook Pro', 'Category 3': 'Other'})
    return normalize(pd.DataFrame([{**base, 'Number': f'INC{i:07d}', **r} for i, r in enumerate(rows)]))


def with_texts(rules, **changes):
    texts = dict(rules.texts)
    for name, fn in changes.items():
        texts[name] = fn(texts[name])
        assert texts[name] != rules.texts[name]
    return rules_from_texts(texts)


# ---------- conversion ----------

def test_converted_kit_rules_reproduce_every_kit_count(converted, kit_run):
    assert converted[2] == 'example-1-repo'
    res = compare_counts(kit_run, pinned_counts(KIT_EXPECTED), KIT_EXPECTED)
    assert res['differences'] == [] and res['passed']
    assert res['compared'] == {'rows': 1, 'mac_tickets': 1, 'theme_counts': 13, 'tag_counts': 19}
    assert (res['rows'], res['mac_tickets']) == (6000, 5771)


def test_converted_kit_rules_match_the_kit_platform_totals(kit_run):
    kit = json.loads(KIT_EXPECTED.read_text())['platforms']
    got = kit_run['platform'].value_counts().to_dict()
    android = int(((kit_run['platform'] == 'mobile') & (kit_run['subtheme'] == 'Android')).sum())
    assert got == {'macOS': kit['macOS'], 'mobile': kit['iOS / iPadOS mobile'] + kit['Android'],
                   'windows': kit['Windows / PC']}
    assert android == kit['Android']


def test_tags_differ_from_the_kit_without_the_two_parity_settings(converted, raw):
    """What tag_fields and the wider applies_to are for: on the defaults, four tags come out lower."""
    rules = load_rules(converted[0])
    plain = with_texts(
        rules,
        tags=lambda t: re.sub(r'(?m)^tag_fields:\n(?:- .*\n)+', '', t),
        themes=lambda t: t.replace('  - Short description\n  - Description\n', ''))
    assert plain.tag_fields == ('Close notes', 'Work notes', 'Additional comments')
    assert plain.themes['template_cleaning']['applies_to'] == ['Work notes', 'Additional comments']
    res = compare_counts(analyze(raw, plain)[0], pinned_counts(KIT_EXPECTED))
    assert {(d['kind'], d['name']) for d in res['differences']} == {
        ('tag_counts', n) for n in ('badge_update', 'self_service_fix', 'compliance_scan_wait', 'filevault_recovery')}
    assert all(d['got'] < d['expected'] for d in res['differences'])


def test_conversion_sets_the_onsite_tag_and_cleaning_fields(converted):
    rules = load_rules(converted[0])
    # keep_close_notes: true in the kit's tags.yaml leaves close notes whole.
    assert rules.themes['template_cleaning']['applies_to'] == [f for f in TEXT_FIELDS if f != 'Close notes']
    assert set(rules.tag_fields) == set(TEXT_FIELDS) and rules.tag_fields[0] == 'Close notes'
    assert rules.themes['template_cleaning']['min_length'] == 41
    assert rules.themes['theme_groups'] == {'Identity cluster': [
        'Smart card login & exemptions', 'FileVault recovery & password sync', 'Account lockout & password reset',
        'Keychain, SSO & certificates']}


def test_conversion_notes_list_what_was_lost_and_what_differs(converted):
    out, notes, _ = converted
    text = (out / NOTES_FILE).read_text()
    assert 'version `example-1`' in text and 'version `example-1-repo`' in text
    for lost in ('escalation', 'kb_title_pattern', 'releases.yaml defaults', 'short_name', 'android_model_pattern'):
        assert lost in text
    assert 'Low-information close notes' in text
    assert notes.warnings == [] and '## Warnings about these rules\n\nNone.' in text
    # The notes sit in the rules folder and the loader must not trip over them.
    assert load_rules(out).version == 'example-1-repo'


def test_source_without_keep_close_notes_cleans_close_notes_too(tmp_path):
    src = source_copy(tmp_path, lambda d: d['tags']['template_removal'].pop('keep_close_notes'))
    out = tmp_path / 'out'
    convert_folder(src, out)
    assert load_rules(out).themes['template_cleaning']['applies_to'] == list(TEXT_FIELDS)
    assert 'close notes included' in (out / NOTES_FILE).read_text()


def test_older_source_form_with_model_prefixes_only(tmp_path):
    def edit(d):
        plat = d['themes']['platform']
        for k in [k for k in plat if k.endswith(('_pattern', '_categories'))]:
            del plat[k]
        plat['mobile_model_prefixes'] = ['iPad', 'iPhone']
    out = tmp_path / 'out'
    convert_folder(source_copy(tmp_path, edit), out)
    rules = load_rules(out)
    assert [p.get('model_pattern') for p in rules.themes['platform']] == ['^(?:iPad|iPhone)', r'^(?:PC\ )']
    assert classify_one(rules, 'cannot sync', '', model='iPad Air')['platform'] == 'mobile'
    assert classify_one(rules, 'cannot sync', '', model='PC Tower')['platform'] == 'windows'
    assert classify_one(rules, 'cannot sync', '', model='MacBook iPad dock')['platform'] == 'macOS'


def test_conversion_warns_about_patterns_and_categories_that_change_meaning(tmp_path):
    def edit(d):
        d['themes']['keyword_rules'][0]['pattern'] = r'Status (of|update)'
        d['themes']['themes'][1]['categories'].append('Smart Card Reader')
        d['subthemes']['themes'][0]['rules'][0]['pattern'] = 'Exemption'
    out = tmp_path / 'out'
    notes, _ = convert_folder(source_copy(tmp_path, edit), out)
    joined = '\n'.join(notes.warnings)
    assert "Keyword pattern for 'Ticket follow-up & admin' has an upper-case letter" in joined
    assert "Sub-theme pattern 'Temporary exemption request' has an upper-case letter" in joined
    assert "Category 'Smart Card Reader' is listed under both" in joined
    assert joined.count('\n') == 2


def test_fallback_and_other_out_of_scope_themes_keep_their_categories(tmp_path):
    def edit(d):
        themes = d['themes']['themes']
        next(t for t in themes if t['key'] == d['themes']['fallback_theme'])['categories'] = ['General Inquiry']
        themes.append({'key': 'LNX', 'name': 'Linux desktops (out of scope)', 'identity_cluster': False,
                       'out_of_scope': True, 'categories': ['Linux Desktop']})
        d['themes']['keyword_rules'].insert(0, {'theme': 'LNX', 'pattern': 'ubuntu'})
    out = tmp_path / 'out'
    notes, _ = convert_folder(source_copy(tmp_path, edit), out)
    rules = load_rules(out)
    assert rules.themes['category_map']['Other / unclassified'] == ['General Inquiry']
    assert rules.themes['category_map']['Linux desktops (out of scope)'] == ['Linux Desktop']
    # Onsite a category under the fallback theme settles the theme; keywords never read the ticket.
    r = classify_one(rules, 'Backup agent stopped', '', category='General Inquiry')
    assert (r['theme'], r['theme_basis']) == ('Other / unclassified', 'category')
    # This tool has no out-of-scope flag besides the platforms, so the notes say where these tickets go.
    for category, short in (('Linux Desktop', 'cannot sync'), ('Other', 'ubuntu login fails')):
        r = classify_one(rules, short, '', category=category)
        assert (r['platform'], r['theme']) == ('macOS', 'Linux desktops (out of scope)')
    assert notes.warnings == [
        "Theme 'Linux desktops (out of scope)' is out of scope onsite. Here only the mobile and Windows themes leave "
        'the Mac analysis, so its tickets count as Mac tickets under this theme on every screen and in every export. '
        'To keep them out, name the mobile or Windows theme in its place in category_map and keyword_rules of the '
        'converted themes.yaml.']
    assert 'Linux desktops (out of scope)' in (out / NOTES_FILE).read_text()


def _repeat_first(entries, field=None, value=None):
    dup = dict(entries[0])
    if field:
        dup[field] = value
    entries.append(dup)


@pytest.mark.parametrize('edit, message', [
    (lambda d: _repeat_first(d['tags']['tags'], 'pattern', 'new card reader'), "tags.yaml tags name: '"),
    (lambda d: _repeat_first(d['subthemes']['themes']), "subthemes.yaml themes theme: 'SC'"),
    (lambda d: _repeat_first(d['themes']['themes'], 'key', 'SC2'), "themes name: 'Smart card login & exemptions'"),
    (lambda d: _repeat_first(d['themes']['themes'], 'name', 'Another name'), "themes key: 'SC'"),
])
def test_conversion_refuses_repeated_names(tmp_path, edit, message):
    """This tool keys tags, sub-theme blocks and themes by name: a second entry would replace the first."""
    with pytest.raises(ConversionError, match=re.escape(message) + '.*appears more than once'):
        convert_folder(source_copy(tmp_path, edit), tmp_path / 'out')
    assert not (tmp_path / 'out').exists()


def test_conversion_refuses_a_folder_holding_another_rule_sets_optional_files(tmp_path):
    """A mobile.yaml at another version (copied in by hand) would stop the folder loading."""
    dst = tmp_path / 'rules'
    shutil.copytree(RULES_EXAMPLE, dst)
    (dst / 'mobile.yaml').write_text('version: example-1\n')
    before = (dst / 'themes.yaml').read_text()
    with pytest.raises(ConversionError, match=re.escape('holds mobile.yaml (version example-1); a rule file at '
                                                        'another version stops the folder loading with the '
                                                        'converted files (version example-1-repo)')):
        convert_folder(KIT_RULES, dst, overwrite=True)
    assert (dst / 'themes.yaml').read_text() == before


def test_conversion_keeps_a_mobile_yaml_added_under_the_converted_version(tmp_path, package_rules):
    """The notes suggest adding a mobile.yaml; converting again must not refuse it."""
    out = tmp_path / 'out'
    convert_folder(KIT_RULES, out)
    (out / 'mobile.yaml').write_text(set_version(package_rules.texts['mobile'], 'example-1-repo'))
    assert load_rules(out).mobile
    convert_folder(KIT_RULES, out, overwrite=True)
    assert load_rules(out).mobile


def test_conversion_never_writes_through_a_link(tmp_path):
    src = source_copy(tmp_path, lambda d: None)
    before = (src / 'themes.yaml').read_text()
    out = tmp_path / 'out'
    out.mkdir()
    (out / 'themes.yaml').symlink_to(src / 'themes.yaml')
    with pytest.raises(ConversionError, match='themes.yaml is a link to'):
        convert_folder(src, out, overwrite=True)
    assert (src / 'themes.yaml').read_text() == before
    # A dangling link would create its target somewhere else.
    (out / 'themes.yaml').unlink()
    (out / NOTES_FILE).symlink_to(tmp_path / 'elsewhere.md')
    with pytest.raises(ConversionError, match='is a link to'):
        convert_folder(src, out)
    assert not (tmp_path / 'elsewhere.md').exists()


def test_conversion_refuses_a_folder_with_versions_saved_from_the_app(tmp_path):
    out = tmp_path / 'out'
    convert_folder(KIT_RULES, out)
    save_rules(load_rules(out).texts, out, 'org-2', note='tuned')
    with pytest.raises(ConversionError, match='saved from the app'):
        convert_folder(KIT_RULES, out, overwrite=True)
    assert load_rules(out).version == 'org-2'


def test_source_version_given_through_a_merge_key(tmp_path):
    src = source_copy(tmp_path, lambda d: None)
    f = src / 'themes.yaml'
    f.write_text(f.read_text().replace('version: example-1', 'meta: &m {version: example-1}\n<<: *m', 1))
    assert convert_folder(src, tmp_path / 'out')[1] == 'example-1-repo'


def test_rule_file_version_in_the_folder_is_shown_as_written(tmp_path):
    """2.10 unquoted is read as 2.1, so the fix is to quote it; the message says so."""
    out = tmp_path / 'out'
    out.mkdir()
    (out / 'mobile.yaml').write_text('version: 2.10\n')
    with pytest.raises(ConversionError, match=re.escape("mobile.yaml (version 2.10 unquoted, read as 2.1); a rule file")
                       + ".*" + re.escape("give it the line version: '2.10' (quoted)")):
        convert_folder(KIT_RULES, out, version='2.10')
    (out / 'mobile.yaml').write_text('{}\n')
    with pytest.raises(ConversionError, match=re.escape('mobile.yaml (no version); a rule file')):
        convert_folder(KIT_RULES, out, version='2.10')
    (out / 'mobile.yaml').write_text("version: '2.10'\n")
    convert_folder(KIT_RULES, out, version='2.10')
    assert load_rules(out).version == '2.10'


def test_conversion_names_the_destination_in_its_errors(tmp_path):
    out = tmp_path / 'out'
    (out / 'mobile.yaml').mkdir(parents=True)
    with pytest.raises(ConversionError, match=re.escape(f'--to {out}: mobile.yaml')):
        convert_folder(KIT_RULES, out)
    link = tmp_path / 'gone'
    link.symlink_to(tmp_path / 'missing')
    with pytest.raises(ConversionError, match=re.escape(f'--to is a link to a folder that does not exist: {link}')):
        convert_folder(KIT_RULES, link)


def test_source_without_a_version_needs_one_given(tmp_path):
    src = source_copy(tmp_path, lambda d: d['themes'].pop('version'))
    with pytest.raises(ConversionError, match=re.escape(f'themes.yaml in {src} has no version; pass --version')):
        convert_folder(src, tmp_path / 'out')
    convert_folder(src, tmp_path / 'out', version='site-1')
    assert (tmp_path / 'out' / 'themes.yaml').read_text().startswith('# Converted from onsite rules version (none) ')


def test_source_version_is_read_as_written(tmp_path):
    """Read as YAML, 2.10 is the number 2.1, and 2.1 and 2.10 would convert to one version."""
    src = source_copy(tmp_path, lambda d: None)
    for f in src.glob('*.yaml'):
        f.write_text(f.read_text().replace('version: example-1', 'version: 2.10'))
    _, version = convert_folder(src, tmp_path / 'out')
    assert version == '2.10-repo' == load_rules(tmp_path / 'out').version
    assert 'Source: onsite schema, version `2.10`' in (tmp_path / 'out' / NOTES_FILE).read_text()
    assert (tmp_path / 'out' / 'themes.yaml').read_text().startswith('# Converted from onsite rules version 2.10 ')


def test_category_under_a_platform_theme_and_a_mac_theme_is_a_conflict(tmp_path):
    def edit(d):
        themes = d['themes']['themes']
        mob = next(t for t in themes if t['key'] == d['themes']['platform']['mobile_theme'])
        mob['categories'] = ['Kiosk Devices']
        themes.remove(mob)
        themes.insert(0, mob)
        themes[1]['categories'] = [*themes[1]['categories'], 'Kiosk Devices']
        themes[2]['categories'] = [*themes[2]['categories'], 365]
        themes[3]['categories'] = [*themes[3]['categories'], '365']
    notes, _ = convert_folder(source_copy(tmp_path, edit), tmp_path / 'out')
    assert len(notes.warnings) == 2
    assert notes.warnings[0].startswith(f"Category 'Kiosk Devices' is listed under both {MOBILE!r}")
    assert notes.warnings[1].startswith("Category '365' is listed under both")


@pytest.mark.parametrize('first, warned', [('MOB', True), ('WIN', False)])
def test_category_under_both_platform_themes(tmp_path, first, warned):
    """The mobile platform rule runs first here; onsite the later theme wins."""
    def edit(d):
        themes = d['themes']['themes']
        plat = [t for t in themes if t['key'] in ('MOB', 'WIN')]
        for t in plat:
            themes.remove(t)
            t['categories'] = ['Shared Device']
        themes[:0] = sorted(plat, key=lambda t: t['key'] != first)
    notes, _ = convert_folder(source_copy(tmp_path, edit), tmp_path / 'out')
    assert notes.warnings == ([f"Category 'Shared Device' is listed under both {MOBILE!r} and {WINDOWS!r}. "
                               f'Onsite the later theme wins; here {MOBILE!r} does.'] if warned else [])
    assert classify_one(load_rules(tmp_path / 'out'), 'x', '', category='Shared Device')['platform'] == 'mobile'


def test_category_repeated_in_one_theme_or_generic_is_not_a_conflict(tmp_path):
    def edit(d):
        themes = [t for t in d['themes']['themes'] if t.get('categories')]
        cats = themes[0]['categories']
        cats += [cats[0], 365, '365', cats[0] + ' ']
        for t in themes[:2]:
            t['categories'] = [*t['categories'], 'Other']   # a generic category
        # The classifiers strip the value, so this would send every "Other" ticket to mobile.
        next(t for t in d['themes']['themes'] if t['key'] == 'MOB')['categories'] = ['Other ']
    notes, _ = convert_folder(source_copy(tmp_path, edit), tmp_path / 'out')
    assert notes.warnings == []
    assert classify_one(load_rules(tmp_path / 'out'), 'x', '', category='Other')['platform'] == 'macOS'


@pytest.mark.parametrize('edit, where', [
    (lambda d: d['themes']['platform'].update(mobile_model_prefixes='iPad'), 'platform.mobile_model_prefixes'),
    (lambda d: d['themes']['platform'].update(windows_categories='PC'), 'platform.windows_categories'),
    (lambda d: d['themes']['themes'][0].update(categories='Smart Card'), 'SC categories'),
    (lambda d: d['themes'].update(generic_categories='Other'), 'generic_categories'),
    (lambda d: d['tags']['template_removal'].update(always_drop_substrings='DO NOT DELETE'),
     'always_drop_substrings'),
    (lambda d: d['releases'].update(update_sensitive_themes='SC'), 'update_sensitive_themes'),
])
def test_conversion_refuses_a_single_value_where_a_list_belongs(tmp_path, edit, where):
    """Read as a list, a string is one entry per character: 'PC' would make every model starting P or C Windows."""
    with pytest.raises(ConversionError, match=re.escape(where) + ' must be a list, not str'):
        convert_folder(source_copy(tmp_path, edit), tmp_path / 'out')


def test_conversion_refuses_its_own_source_under_another_letter_case(tmp_path):
    src = source_copy(tmp_path, lambda d: None)
    if not (tmp_path / 'SOURCE').exists():
        pytest.skip('case-sensitive file system')
    before = (src / 'themes.yaml').read_text()
    with pytest.raises(ConversionError, match='different folder'):
        convert_folder(src, tmp_path / 'SOURCE', overwrite=True)
    assert (src / 'themes.yaml').read_text() == before


@pytest.mark.parametrize('source, version', [('été-2031', 'été-2031-repo'), ('.1', '1-repo'),
                                             ('v1 (draft)', 'v1--draft--repo'),
                                             ('not a version!', 'not-a-version--repo')])
def test_default_version_is_one_the_rule_check_accepts(tmp_path, source, version):
    src = source_copy(tmp_path, lambda d: [doc.update(version=source) for doc in d.values()])
    assert convert_folder(src, tmp_path / 'out')[1] == version == load_rules(tmp_path / 'out').version


def test_unusable_version_is_refused_before_anything_is_written(tmp_path):
    with pytest.raises(ConversionError, match="version '-org'"):
        convert_folder(KIT_RULES, tmp_path / 'out', version='-org')
    assert not (tmp_path / 'out').exists()


@pytest.mark.parametrize('change', [
    lambda rules: rules.pop(),
    # The sub-theme text can hold a line break, which '^.*$' does not match without a multiline flag.
    lambda rules: rules[-1].update(pattern='^.*$'),
])
def test_theme_without_a_catch_all_gets_the_default_subtheme(tmp_path, change):
    def edit(d):
        change(d['subthemes']['themes'][0]['rules'])
    out = tmp_path / 'out'
    convert_folder(source_copy(tmp_path, edit), out)
    last = load_rules(out).subthemes['subthemes']['Smart card login & exemptions'][-1]
    assert last == {'name': 'Other', 'pattern': '.*'}


@pytest.mark.parametrize('edit, message', [
    (lambda d: d['themes']['keyword_rules'].append({'theme': 'NOPE', 'pattern': 'x'}), "theme key 'NOPE'"),
    (lambda d: d['themes'].pop('fallback_theme'), 'do not have the onsite shape'),
    (lambda d: d['themes'].update(themes='SC'), 'no `themes` list'),
    (lambda d: d['tags'].update(tags=[{'name': 'broken', 'pattern': '('}]), 'do not pass the rule check'),
])
def test_conversion_refuses_source_rules_it_cannot_use(tmp_path, edit, message):
    src = source_copy(tmp_path, edit)
    with pytest.raises(ConversionError, match=re.escape(message)):
        convert_folder(src, tmp_path / 'out')


def _add_tag(pattern):
    return lambda d: d['tags']['tags'].append({'name': 'widget repair', 'pattern': pattern})


# Issue 1: a tag repeating a list of words of different lengths stopped the onsite rules converting.
def test_tag_repeating_a_word_list_converts(tmp_path):
    out = tmp_path / 'out'
    convert_folder(source_copy(tmp_path, _add_tag(r'(fix|swap)\w* (a |the |them |new )*(blue )?widget')), out)
    assert load_rules(out).tags['tags']['widget repair'].startswith('(?i)')


def test_refusal_says_to_fix_the_source_rules(tmp_path):
    src = source_copy(tmp_path, _add_tag(r'(?:the |the )*widget$'))
    with pytest.raises(ConversionError) as e:
        convert_folder(src, tmp_path / 'out')
    assert f'fix the rule in the source rules in {src}' in str(e.value)
    assert 'is lost when the source is converted again' in str(e.value)
    assert 'widget repair' in str(e.value)


def test_conversion_refuses_rules_already_in_this_schema_and_missing_files(tmp_path):
    with pytest.raises(ConversionError, match='does not look like the onsite schema'):
        convert_folder(RULES_EXAMPLE, tmp_path / 'out')
    assert not (tmp_path / 'out').exists()
    src = source_copy(tmp_path, lambda d: None)
    (src / 'tags.yaml').unlink()
    with pytest.raises(ConversionError, match='missing .*tags.yaml'):
        convert_folder(src, tmp_path / 'out')
    with pytest.raises(ConversionError, match='rules folder not found'):
        convert_folder(tmp_path / 'nowhere', tmp_path / 'out')
    with pytest.raises(ConversionError, match='rules folder is a file, not a folder'):
        convert_folder(src / 'themes.yaml', tmp_path / 'out')


def test_conversion_never_overwrites_without_being_told(tmp_path):
    out = tmp_path / 'out'
    convert_folder(KIT_RULES, out)
    with pytest.raises(ConversionError, match='already holds themes.yaml'):
        convert_folder(KIT_RULES, out)
    _, version = convert_folder(KIT_RULES, out, version='org-2', overwrite=True)
    assert load_rules(out).version == version == 'org-2'
    with pytest.raises(ConversionError, match='different folder'):
        convert_folder(KIT_RULES, KIT_RULES, overwrite=True)
    assert yaml.safe_load((KIT_RULES / 'themes.yaml').read_text())['version'] == 'example-1'


def test_convert_rules_command(tmp_path, capsys):
    out = tmp_path / 'out'
    assert main(['convert-rules', '--from', str(KIT_RULES), '--to', str(out), '--version', 'org-1']) == 0
    printed = capsys.readouterr().out
    assert 'version org-1' in printed and '4 behavior differences, 0 warnings' in printed
    assert load_rules(out).version == 'org-1'
    assert main(['convert-rules', '--from', str(KIT_RULES), '--to', str(out)]) == 2
    cap = capsys.readouterr()
    assert cap.err.startswith('error: ') and 'pass --overwrite' in cap.err and cap.out == ''
    assert main(['convert-rules', '--from', str(RULES_EXAMPLE), '--to', str(tmp_path / 'other')]) == 2


# ---------- a rule that names a platform theme moves the ticket ----------

def platform_rules(example_rules, theme: str, where: str):
    if where == 'keyword':
        return with_texts(example_rules, themes=lambda t: t.replace(
            'keyword_rules:\n', f"keyword_rules:\n  - {{theme: '{theme}', pattern: '(?i)kiosk tablet|thin client'}}\n", 1))
    return with_texts(example_rules, themes=lambda t: t.replace(
        'category_map:\n', f"category_map:\n  '{theme}': [Kiosk Devices]\n", 1))


@pytest.mark.parametrize('theme, platform, subtheme', [(MOBILE, 'mobile', 'Unknown'), (WINDOWS, 'windows', 'Windows')])
def test_keyword_rule_for_a_platform_theme_moves_the_ticket(example_rules, theme, platform, subtheme):
    rules = platform_rules(example_rules, theme, 'keyword')
    r = classify_one(rules, 'Kiosk tablet frozen, thin client too', 'Screen does not respond.')
    assert (r['platform'], r['theme'], r['theme_basis'], r['subtheme']) == (platform, theme, 'keyword-short', subtheme)
    late = classify_one(rules, 'Frozen', 'The thin client does not respond.')
    assert (late['platform'], late['theme_basis']) == (platform, 'keyword-long')
    # Before, the ticket kept the macOS platform and counted as a Mac ticket under an out-of-scope theme.
    assert classify_one(example_rules, 'Kiosk tablet frozen, thin client too', '')['platform'] == 'macOS'


def test_category_for_a_platform_theme_moves_the_ticket(example_rules):
    rules = platform_rules(example_rules, MOBILE, 'category')
    r = classify_one(rules, 'Frozen', 'Screen does not respond.', category='Kiosk Devices')
    assert (r['platform'], r['theme'], r['theme_basis'], r['subtheme']) == ('mobile', MOBILE, 'category', 'Unknown')


def test_moved_tickets_leave_the_mac_counts(example_rules):
    rules = platform_rules(example_rules, MOBILE, 'keyword')
    df = tickets([{'Short description': 'Kiosk tablet frozen'}, {'Short description': 'FileVault recovery key'}])
    out, _ = analyze(df, rules)
    assert list(out['platform']) == ['mobile', 'macOS']
    assert MOBILE not in set(out.loc[out['platform'] == 'macOS', 'theme'])


def test_platform_theme_rules_must_say_which_platform(example_rules):
    shared = lambda t: re.sub(r'(?m)^(\s*windows:\s*).*$', lambda m: m.group(1) + repr(MOBILE), t, count=1)
    one_theme = with_texts(example_rules, themes=shared)
    assert one_theme.themes['platform_theme'] == {'mobile': MOBILE, 'windows': MOBILE}
    with pytest.raises(RulesError, match='theme of both mobile and windows'):
        platform_rules(one_theme, MOBILE, 'keyword')
    with pytest.raises(RulesError, match='is a platform theme'):
        with_texts(example_rules, themes=lambda t: re.sub(r'(?m)^unclassified_theme:.*$',
                                                           f"unclassified_theme: '{WINDOWS}'", t))


# ---------- tag_fields and template cleaning of every text field ----------

@pytest.mark.parametrize('value', ['Description', '[]', '[Resolution]', '[Description, Description]', '{a: 1}'])
def test_tag_fields_must_name_text_fields(example_rules, value):
    with pytest.raises(RulesError, match='tag_fields'):
        with_texts(example_rules, tags=lambda t: t.replace('tags:\n', f'tag_fields: {value}\ntags:\n', 1))


def test_tag_fields_decide_what_the_tag_rules_read(example_rules):
    df = tickets([{'Short description': 'Reader', 'Description': 'Desk replaced the card reader last week.',
                   'Close notes': 'Granted exemption until the new badge arrives.'}])
    default, _ = analyze(df, example_rules)
    assert default.loc[0, 'tags'] == ('badge_update', 'exemption_granted')
    fields = lambda value: with_texts(example_rules, tags=lambda t: t.replace(
        'tags:\n', f'tag_fields: {value}\ntags:\n', 1))
    both, _ = analyze(df, fields('[Close notes, Description]'))
    assert both.loc[0, 'tags'] == ('badge_update', 'exemption_granted', 'reader_replaced')
    from ticket_analysis.pipeline.run import tag_evidence
    assert 'Desk replaced the card reader' in tag_evidence(both, fields('[Close notes, Description]'))[0][
        'reader_replaced']
    only_desc, _ = analyze(df, fields('[Description]'))
    assert only_desc.loc[0, 'tags'] == ('reader_replaced',)


def test_template_cleaning_reaches_the_description(example_rules):
    """A description repeated on many tickets is template text once applies_to names the field."""
    form = 'Requesting a replacement: the desk replaced the card reader before and it failed again.'
    rows = [{'Short description': f'Reader {i}', 'Description': form, 'Close notes': 'Resolved.'} for i in range(30)]
    rows.append({'Short description': 'Reader', 'Description': 'Technician replaced the card reader today.',
                 'Close notes': 'Resolved.'})
    df = tickets(rows)
    tagged = lambda t: t.replace('tags:\n', 'tag_fields: [Close notes, Description]\ntags:\n', 1)
    kept, info = analyze(df, with_texts(example_rules, tags=tagged))
    assert (kept['tags'] == ('reader_replaced',)).sum() == 31 and info.template_lines == 0
    wide = lambda t: re.sub(r'applies_to: \[[^\]]*\]', 'applies_to: [Description, Work notes]', t, count=1)
    cleaned, info = analyze(df, with_texts(example_rules, tags=tagged, themes=wide))
    assert (cleaned['tags'] == ('reader_replaced',)).sum() == 1 and info.template_lines == 1
    assert cleaned.loc[30, 'tags'] == ('reader_replaced',)
    # The cleaned copy is for tagging only: the ticket keeps its description.
    assert list(cleaned['Description']) == list(df['Description'])


def test_cleaned_close_notes_still_decide_the_low_information_flag(example_rules):
    note = 'Closing this request because the user did not answer three contact attempts in a row.'
    df = tickets([{'Short description': f'Request {i}', 'Close notes': note} for i in range(30)]
                 + [{'Short description': 'Other', 'Close notes': 'Resolved.'}])
    wide = lambda t: re.sub(r'applies_to: \[[^\]]*\]', 'applies_to: [Close notes]', t, count=1)
    out, info = analyze(df, with_texts(example_rules, themes=wide))
    assert info.template_lines == 1
    assert list(out['low_info']) == [False] * 30 + [True]


def test_methodology_names_the_cleaned_and_tagged_fields(converted, kit_analyzed):
    from ticket_analysis.export.common import ExportContext
    from ticket_analysis.export.methodology import methodology_note
    note = methodology_note(ExportContext.build(*kit_analyzed, load_rules(converted[0])))
    assert 'in short description, description, work notes and additional comments, lines seen' in note
    assert 'Close notes are never cleaned.' in note
    assert ('pattern rules in tags.yaml over close notes, work notes, additional comments, short description and '
            'description' in note)
    # Converted rules have no mobile.yaml, so the note must not describe that step.
    assert 'mobile.yaml' not in note


def test_methodology_describes_the_mobile_step_when_the_rules_have_one(analyzed, package_rules):
    from ticket_analysis.export.common import ExportContext
    from ticket_analysis.export.methodology import methodology_note
    assert package_rules.mobile
    assert 'Mobile tickets also get a mobile theme from mobile.yaml.' in methodology_note(
        ExportContext.build(*analyzed, package_rules))


# ---------- check --expected with pinned counts ----------

def pinned_file(tmp_path, kit_run, **changes) -> Path:
    mac = kit_run[kit_run['platform'] == 'macOS']
    doc = {'window': ['2031-01-01', '2031-12-31'], 'rows': len(kit_run), 'mac_tickets': len(mac),
           'theme_counts': mac['theme'].value_counts().to_dict(),
           'subtheme_counts': {t: g['subtheme'].value_counts().to_dict() for t, g in mac.groupby('theme')}}
    doc.update(changes)
    path = tmp_path / 'local' / 'expected.yaml'
    path.parent.mkdir(exist_ok=True)
    path.write_text(yaml.safe_dump(doc, sort_keys=False))
    return path


def test_check_with_pinned_counts_passes_when_every_count_matches(converted, kit_run, tmp_path, capsys):
    path = pinned_file(tmp_path, kit_run)
    assert main(['check', '--rules', str(converted[0]), '--expected', str(path)]) == 0
    res = json.loads(capsys.readouterr().out)
    assert res['passed'] and res['differences'] == [] and res['rules_version'] == 'example-1-repo'
    mac = kit_run[kit_run['platform'] == 'macOS']
    assert res['compared']['theme_counts'] == 13
    assert res['compared']['subtheme_counts'] == mac.groupby(['theme', 'subtheme']).ngroups > 13


def test_check_with_pinned_counts_lists_each_difference(converted, kit_run, tmp_path, capsys):
    mac = kit_run[kit_run['platform'] == 'macOS']
    themes = mac['theme'].value_counts().to_dict()
    themes['Backup'] += 2
    themes['Retired theme'] = 4
    path = pinned_file(tmp_path, kit_run, theme_counts=themes, rows=len(kit_run) + 1)
    out_json = tmp_path / 'result.json'
    assert main(['check', '--rules', str(converted[0]), '--expected', str(path), '--json', str(out_json)]) == 1
    res = json.loads(capsys.readouterr().out)
    assert res == json.loads(out_json.read_text())
    assert not res['passed']
    assert {(d['kind'], d['name'], d['got'], d['expected']) for d in res['differences']} == {
        ('rows', 'rows', 6000, 6001), ('theme_counts', 'Backup', 153, 155),
        ('theme_counts', 'Retired theme', 0, 4)}


def test_pinned_window_limits_the_tickets_counted(kit_run):
    march = kit_run[kit_run['Created'].dt.month == 3]
    res = compare_counts(kit_run, {'window': ['2031-03-01', '2031-03-31'], 'rows': len(march),
                                   'theme_counts': march[march['platform'] == 'macOS']['theme'].value_counts().to_dict()})
    assert res['passed'] and res['rows'] == len(march) < len(kit_run) and res['window'] == ['2031-03-01', '2031-03-31']


def test_pinned_window_and_totals_as_the_kit_writes_them(kit_run, tmp_path):
    """A YAML timestamp in the window is read as its day; a total given under both its names must agree."""
    march = kit_run[kit_run['Created'].dt.month == 3]
    path = tmp_path / 'expected.yaml'
    path.write_text(f'window: [2031-03-01 00:00:00, 2031-03-31 23:59:59]\nrows: {len(march)}\n'
                    f'rows_in_window: {len(march)}\ntheme_counts: {{}}\n')
    res = compare_counts(kit_run, pinned_counts(path), path)
    assert res['window'] == ['2031-03-01', '2031-03-31'] and res['rows'] == len(march)
    assert res['compared']['rows'] == 1 and not [d for d in res['differences'] if d['kind'] == 'rows']


def test_blank_pinned_subtheme_stands_for_unspecified(example_rules):
    """The onsite tool leaves the sub-theme blank for a theme with no sub-theme rules."""
    rules = with_texts(example_rules, subthemes=lambda t: re.sub(r'(?m)^  Backup:.*\n', '', t))
    assert 'Backup' not in rules.subthemes['subthemes']
    out, _ = analyze(tickets([{'Short description': 'Backup agent stopped'}] * 3), rules)
    assert list(out['subtheme']) == ['Unspecified'] * 3
    res = compare_counts(out, {'subtheme_counts': {'Backup': {'': 3}}})
    assert res['passed'] and res['compared'] == {'subtheme_counts': 1}
    res = compare_counts(out, {'subtheme_counts': {'Backup': {'': 2}}})
    assert res['differences'] == [{'kind': 'subtheme_counts', 'name': 'Backup / Unspecified', 'got': 3, 'expected': 2}]


def test_pinned_counts_file_is_told_from_planted_values(tmp_path):
    assert pinned_counts(EXPECTED) is None
    assert set(pinned_counts(KIT_EXPECTED)) >= {'theme_counts', 'tag_counts', 'window'}
    empty = tmp_path / 'expected.yaml'
    empty.write_text('rows: 10\n')
    with pytest.raises(CheckInputError, match='needs theme_counts or subtheme_counts'):
        pinned_counts(empty)
    empty.write_text('theme_counts: [unclosed\n')
    with pytest.raises(CheckInputError, match='cannot be read as YAML'):
        pinned_counts(empty)


@pytest.mark.parametrize('doc, message', [
    ({'theme_counts': {'Backup': 'many'}}, 'expected a whole number'),
    ({'theme_counts': {'Backup': True}}, 'expected a whole number'),
    ({'theme_counts': {'Backup': -1}}, 'expected a whole number'),
    ({'theme_counts': ['Backup']}, 'expected a mapping of name to count'),
    ({'subtheme_counts': {'Backup': 3}}, 'expected a mapping of name to count'),
    ({'subtheme_counts': ['Backup']}, 'expected a mapping of theme'),
    ({'theme_counts': {}, 'window': ['2031-13-01', '2031-12-31']}, 'window'),
    ({'theme_counts': {}, 'window': ['2031-12-31', '2031-01-01']}, 'is after'),
    ({'theme_counts': {}, 'window': '2031'}, 'window'),
    ({'theme_counts': {}, 'rows': 1.5}, 'expected a whole number'),
    ({'theme_counts': {}, 'rows': 6000, 'rows_in_window': 5999}, r'rows \(6000\) and rows_in_window \(5999\) are two'),
    ({'theme_counts': {}, 'mac_in_scope': 5771, 'mac_tickets': 1}, r'mac_tickets \(1\) and mac_in_scope \(5771\)'),
])
def test_pinned_counts_with_unusable_values_are_refused(kit_run, doc, message):
    with pytest.raises(CheckInputError, match=message):
        compare_counts(kit_run, doc, 'expected.yaml')


def test_check_reports_unusable_pinned_counts_in_one_line(converted, tmp_path, capsys, monkeypatch):
    import ticket_analysis.acceptance as A
    path = tmp_path / 'expected.yaml'
    path.write_text('theme_counts: {Backup: many}\n')
    # A typo in the pinned file is reported before the export is read, not after a full analysis.
    monkeypatch.setattr(A, 'load_exports', lambda *a: pytest.fail('the export was read before the pinned file'))
    assert main(['check', '--rules', str(converted[0]), '--expected', str(path)]) == 2
    err = capsys.readouterr().err
    assert err.startswith('error: ') and 'Backup' in err and 'Traceback' not in err


def test_check_without_pinned_counts_is_still_the_synthetic_check(capsys):
    assert main(['check']) == 0
    res = json.loads(capsys.readouterr().out)
    assert res['rules_version'] == 'example-1' and res['checks']['theme_accuracy']


# ---------- the explorer says what the tag rules read ----------

def test_explorer_names_the_fields_the_tag_rules_read(converted):
    from streamlit.testing.v1 import AppTest
    at = AppTest.from_function(app_screen, args=('explorer',), default_timeout=APP_TIMEOUT)
    at.session_state['rules'] = load_rules(converted[0])
    at.run()
    # AppTest has no dataframe selection API; the widget state is what a click in the browser sends.
    at.session_state[at.session_state['_ex_key']] = {'selection': {'rows': [0], 'columns': [], 'cells': []}}
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    line = next(c.value for c in at.caption if c.value.startswith('The tag rules read'))
    assert 'Close notes, Work notes, Additional comments, Short description, Description' in line
