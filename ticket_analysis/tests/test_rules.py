"""Rule order, validation and versioned saves."""
import re
import shutil
from pathlib import Path

import pytest
import yaml

from ticket_analysis.acceptance import score
from ticket_analysis.app.screens.rule_tuning import preview
from ticket_analysis.app.state import _cache_key
from ticket_analysis.pipeline.classify import ThemeClassifier
from ticket_analysis.pipeline.metrics import add_repeat_flags
from ticket_analysis.pipeline.rules import (RulesError, history_texts, history_versions, load_rules, rules_from_texts,
                                            save_rules)
from ticket_analysis.pipeline.run import analyze

from .conftest import RULES_EXAMPLE


def _reorder_keyword_rules(texts):
    th = yaml.safe_load(texts['themes'])
    kr = th['keyword_rules']
    kr[0], kr[1] = kr[1], kr[0]
    # Put the broad Account rule ahead of everything: generic-category tickets drift to it.
    kr.insert(0, kr.pop())
    return dict(texts, themes=yaml.safe_dump(th, sort_keys=False))


def test_rule_order_matters(raw, example_rules, analyzed_example, truth):
    exp = {'android_tickets': 15, 'planted_releases': []}
    base_out, _ = analyzed_example
    swapped = rules_from_texts(_reorder_keyword_rules(example_rules.texts))
    new_out, _ = analyze(raw, swapped)
    before = score(base_out, example_rules, truth, exp, 0)['theme_accuracy']
    after = score(new_out, swapped, truth, exp, 0)['theme_accuracy']
    assert after < before

    # A slice is enough to see tickets move, and preview classifies all it is given.
    moved, _, flows, sample, _, _ = preview(add_repeat_flags(base_out).head(1000),
                                            _reorder_keyword_rules(example_rules.texts))
    assert moved > 0
    assert flows['tickets'].sum() == moved
    assert set(flows['to']) >= {'Account lockout & password reset'}
    assert len(sample) == moved


def test_status_update_goes_to_admin(example_rules):
    tc = ThemeClassifier.from_rules(example_rules.themes)
    assert tc('MacOS', 'Ticket status update', '') == ('Ticket follow-up & admin', 'keyword-short')
    assert tc('Disk Encryption', 'anything', '') == ('FileVault recovery & password sync', 'category')
    assert tc('Other', 'nothing useful', 'user forgot the FileVault password')[1] == 'keyword-long'
    assert tc('', 'zzz', 'zzz') == ('Other / unclassified', 'none')


def test_version_mismatch_rejected(example_rules):
    texts = dict(example_rules.texts)
    texts['tags'] = texts['tags'].replace('version: example-1', 'version: other')
    with pytest.raises(RulesError, match='disagree on version'):
        rules_from_texts(texts)


def test_bad_regex_rejected(example_rules):
    texts = dict(example_rules.texts, tags=example_rules.texts['tags'] + '\n  broken: "(unclosed"\n')
    with pytest.raises(RulesError, match='broken'):
        rules_from_texts(texts)


# Plan M1: a pattern that backtracks without end is refused before it can stop the app on one ticket.
@pytest.mark.parametrize('pattern', [r'(a+)+$', r'(\w+\s*)+$', r'(a|aa)+$', r'^(\s*\w+\s*)*$', r'((a+)b?)+$',
                                     r'(?:\d+|\w+)+$'])
def test_backtracking_pattern_rejected_quickly(example_rules, pattern):
    import time
    texts = dict(example_rules.texts, tags=example_rules.texts['tags'] + f"\n  slow_tag: '{pattern}'\n")
    t = time.perf_counter()
    with pytest.raises(RulesError, match=r'slow_tag: pattern .* can backtrack without end'):
        rules_from_texts(texts)
    assert time.perf_counter() - t < 1


@pytest.mark.parametrize('pattern', [r'(?:\s+\w+)+', r'(?:a+b)+', r'(?:a++)+', r'(?>a+)+', r'(?:a+)++',
                                     r'(?:mac|macos)+', r'(?:\w+\s+){0,3}vpn', r'(?:[a-z]+\.)+com', r'(?:\w|\d)+$'])
def test_patterns_that_cannot_backtrack_without_end_accepted(pattern):
    from ticket_analysis.pipeline.regex_guard import backtracking_problem
    assert backtracking_problem(pattern) is None


# Issue 1: an onsite tag repeated a list of words of different lengths, which the check took for (a|aa)+ and
# refused, so the onsite rules did not convert. Fixed words, none the start of another, match each round one way.
WORD_LIST = r'(?i)(fix|swap)\w* (a |the |them |new )*(blue )?widget'


@pytest.mark.parametrize('pattern', [WORD_LIST, r'(a |the |them |new )*x$', r'(?:the |them )+x$',
                                     r'(?i)(?:A |the |them )*x$', r'(?:ab|cd|e)+$'])
def test_word_lists_where_no_word_starts_another_accepted(pattern):
    from ticket_analysis.pipeline.regex_guard import backtracking_problem
    assert backtracking_problem(pattern) is None


def test_word_list_tag_passes_the_rule_check(example_rules):
    texts = dict(example_rules.texts, tags=example_rules.texts['tags'] + f"\n  word_list: '{WORD_LIST}'\n")
    assert 'word_list' in rules_from_texts(texts).tags['tags']


# Each splits one text two ways per round, so a failing text takes time that doubles with every round. The last
# three were accepted before: the same word twice (re moves its shared start out of the branch), and words that
# (?i) makes one (s and ſ are one letter to it).
@pytest.mark.parametrize('pattern', [r'(?:a b |a |b )*c$', r'(?:ab|a|b)+$', r'(?i)(?:The |the |a )*x$',
                                     r'(?:the |the )*x$', r'(?i)(?:The |the )*x$', r'(?i)(?:sa|ſa)+x$'])
def test_word_lists_that_split_one_text_two_ways_rejected(pattern):
    from ticket_analysis.pipeline.regex_guard import backtracking_problem
    assert backtracking_problem(pattern) is not None


def test_word_list_fails_a_long_text_quickly():
    import time
    text = 'Fix ' + 'the them a new ' * 20_000  # 300,004 characters with no widget at the end
    t = time.perf_counter()
    assert re.search(WORD_LIST, text) is None
    assert time.perf_counter() - t < 1


def test_save_new_version_keeps_history(tmp_path):
    d = tmp_path / 'rules'
    shutil.copytree(RULES_EXAMPLE, d)
    r = load_rules(d)
    texts = dict(r.texts, releases=r.texts['releases'].replace('rollout_business_days: 8', 'rollout_business_days: 9'))
    new = save_rules(texts, d, 'example-1.1', note='longer Alpha window', author='tester')
    assert new.version == 'example-1.1'
    reloaded = load_rules(d)
    assert reloaded.version == 'example-1.1'
    assert reloaded.releases['releases'][0]['rollout_business_days'] == 9
    assert history_versions(d) == ['example-1']
    assert load_rules(d / 'history' / 'example-1').version == 'example-1'
    log = yaml.safe_load((d / 'changelog.yaml').read_text())
    assert log[-1]['version'] == 'example-1.1' and log[-1]['author'] == 'tester'
    with pytest.raises(RulesError):
        save_rules(texts, d, 'example-1.1')


def test_history_texts_round_trip(tmp_path, package_rules):
    dest = tmp_path / 'rules'
    save_rules(package_rules.texts, dest, 'v1')
    save_rules(package_rules.texts, dest, 'v2')
    old = history_texts(dest, 'v1')
    assert set(old) == set(package_rules.texts)
    assert "version: 'v1'" in old['themes']


def test_version_quoted_and_optional_file_removed(tmp_path, package_rules):
    dest = tmp_path / 'rules'
    save_rules(package_rules.texts, dest, '1.1')
    no_mobile = {k: v for k, v in package_rules.texts.items() if k != 'mobile'}
    save_rules(no_mobile, dest, '1.10')
    r = load_rules(dest)
    assert r.version == '1.10' and r.mobile is None
    assert (dest / 'history' / '1.1' / 'mobile.yaml').exists()


def test_bad_release_and_version_rejected(package_rules):
    t = dict(package_rules.texts)
    t['releases'] = t['releases'].replace('rollout_business_days: 8', 'rollout_business_days: 0', 1)
    with pytest.raises(RulesError, match='must be 1 to 260'):
        rules_from_texts(t)
    t = {k: re.sub(r"(?m)^version: .*$", "version: '../../x'", v) for k, v in package_rules.texts.items()}
    with pytest.raises(RulesError, match='letters, digits'):
        rules_from_texts(t)


@pytest.mark.parametrize('edit', [
    lambda t: t.replace('generic_categories:', 'generic_categories: null\nold_generic:', 1),
    lambda t: t.replace('min_length:', 'old_min_length:', 1),
    lambda t: '- a\n- b\n',
])
def test_rule_shapes_that_would_crash_analysis_are_rejected(package_rules, edit):
    t = dict(package_rules.texts, themes=edit(package_rules.texts['themes']))
    with pytest.raises(RulesError):
        rules_from_texts(t)


@pytest.mark.parametrize('name, old, new, message', [
    ('themes', 'unclassified_theme: ', 'unclassified_theme: month\nold_unclassified: ', "'month' is a column name"),
    ('themes', 'unclassified_theme: ', 'unclassified_theme: partial\nold_unclassified: ', "'partial' is a column"),
    ('themes', 'unclassified_theme: ', "unclassified_theme: 'from'\nold_unclassified: ", "'from' is a column"),
    ('themes', 'unclassified_theme: ', "unclassified_theme: ' '\nold_unclassified: ", 'theme name must not be blank'),
    ('tags', 'tags:\n', "tags:\n  theme: 'x'\n", "'theme' is a column name in the exported workbook; rename the tag"),
])
def test_names_the_exports_cannot_hold_are_refused(package_rules, name, old, new, message):
    """A theme named like a row-label column overwrote it (partial) or stopped the workbook (month, from)."""
    t = dict(package_rules.texts)
    assert old in t[name]
    t[name] = t[name].replace(old, new, 1)
    with pytest.raises(RulesError, match=re.escape(message)):
        rules_from_texts(t)


@pytest.mark.parametrize('old, new, message', [
    ('category_map:', 'category_map:\nold_category_map:', 'themes.yaml category_map: expected a mapping, got NoneType'),
    ('generic_categories:', 'generic_categories:\nold_generic:', 'themes.yaml generic_categories: expected a list'),
    ('always_drop_patterns:', "always_drop_patterns: ['(']\n  old_drop:",
     'themes.yaml template_cleaning.always_drop_patterns[0]: invalid regex'),
])
def test_rule_problems_name_the_key(package_rules, old, new, message):
    """An empty required key failed on a trial ticket with a message that named nothing."""
    t = dict(package_rules.texts)
    assert old in t['themes']
    t['themes'] = t['themes'].replace(old, new, 1)
    with pytest.raises(RulesError, match=re.escape(message)):
        rules_from_texts(t)


def test_mobile_keyword_rule_without_a_theme_is_named(package_rules):
    mb = yaml.safe_load(package_rules.texts['mobile'])
    mb['keyword_rules'].insert(0, {'pattern': 'x'})
    with pytest.raises(RulesError, match=re.escape('mobile.yaml keyword_rules[0]: needs theme and pattern')):
        rules_from_texts(dict(package_rules.texts, mobile=yaml.safe_dump(mb, sort_keys=False)))


def test_device_pattern_that_is_not_text_gets_one_message(package_rules):
    sb = yaml.safe_load(package_rules.texts['subthemes'])
    sb['device_pattern'] = 5
    with pytest.raises(RulesError) as e:
        rules_from_texts(dict(package_rules.texts, subthemes=yaml.safe_dump(sb, sort_keys=False)))
    assert str(e.value).count('device_pattern') == 1


def test_tags_as_a_list_is_a_rules_error(package_rules):
    t = dict(package_rules.texts, tags=package_rules.texts['tags'].replace('tags:', 'tags: [a, b]\nold_tags:', 1))
    with pytest.raises(RulesError):
        rules_from_texts(t)


@pytest.mark.parametrize('name,old,new', [
    ('tags', 'tags:\n', 'tags:\n  empty_tag:\n'),
    ('themes', 'min_length:', 'min_length: x\n  old_min_length:'),
])
def test_rules_that_would_crash_analysis_are_refused(package_rules, name, old, new):
    t = dict(package_rules.texts)
    assert old in t[name]
    t[name] = t[name].replace(old, new, 1)
    with pytest.raises(RulesError):
        rules_from_texts(t)


def test_null_optional_lists_are_accepted(package_rules):
    t = dict(package_rules.texts)
    assert 'always_drop_patterns:' in t['themes'] and 'keyword_rules:' in t['mobile']
    t['themes'] = t['themes'].replace('always_drop_patterns:', 'always_drop_patterns:\n  old_drop:', 1)
    t['mobile'] = t['mobile'].replace('keyword_rules:', 'keyword_rules:\nold_rules:', 1)
    rules_from_texts(t)


def test_preview_reports_mobile_theme_changes(analyzed, package_rules):
    out, _ = analyzed
    mb = yaml.safe_load(package_rules.texts['mobile'])
    mb['keyword_rules'].insert(0, {'theme': 'Sign-in & MFA', 'pattern': '(?i).'})
    draft = dict(package_rules.texts, mobile=yaml.safe_dump(mb, sort_keys=False))
    *_, other = preview(add_repeat_flags(out), draft)
    assert other['Mobile theme'] > 0


def test_cache_key_depends_on_file_order(package_rules):
    a, b = ('old.xlsx', b'1'), ('new.xlsx', b'2')
    assert _cache_key([a, b], package_rules) != _cache_key([b, a], package_rules)


def test_duplicate_release_names_rejected(package_rules):
    t = dict(package_rules.texts)
    names = [r['name'] for r in yaml.safe_load(t['releases'])['releases']]
    t['releases'] = t['releases'].replace(f'name: {names[1]}', f'name: {names[0]}', 1)
    with pytest.raises(RulesError, match='more than once'):
        rules_from_texts(t)


def test_check_fails_cleanly_when_planted_release_is_missing(analyzed_example, example_rules, truth):
    out, _ = analyzed_example
    exp = {'android_tickets': 15, 'planted_releases': [{'name': 'Renamed', 'extra_tickets_total': 40}]}
    assert score(out, example_rules, truth, exp, 0)['checks']['release_excess_within_tolerance'] is False
    no_rel = rules_from_texts(dict(example_rules.texts, releases='version: example-1\n'))
    res = score(out, no_rel, truth, exp, 0)
    assert res['releases'] == [] and res['checks']['release_excess_within_tolerance'] is False
    few = out.head(3)
    exp = {'android_tickets': 0, 'planted_releases': [{'name': n, 'extra_tickets_total': 40}
                                                       for n in [r['name'] for r in example_rules.releases['releases']]]}
    assert score(few, example_rules, truth, exp, 0)['checks']['release_excess_within_tolerance'] is False


def test_check_with_one_unmeasurable_release(analyzed_example, example_rules, truth):
    """Alpha measurable, Charlie outside the data: the missing numbers arrive as NaN, not None."""
    out, _ = analyzed_example
    few = out[out['Created'] < '2031-06-30']
    exp = {'android_tickets': 0, 'planted_releases': [{'name': r['name'], 'extra_tickets_total': 40}
                                                       for r in example_rules.releases['releases']]}
    res = score(few, example_rules, truth, exp, 0)
    assert res['checks']['release_excess_within_tolerance'] is False
    charlie = next(r for r in res['releases'] if r['name'].startswith('Configuration'))
    assert 'tolerance' not in charlie


@pytest.mark.parametrize('bad', ['[x]', '{a: 1}', 'null', 'true'])
def test_release_name_must_be_text(package_rules, bad):
    t = dict(package_rules.texts)
    names = [r['name'] for r in yaml.safe_load(t['releases'])['releases']]
    t['releases'] = t['releases'].replace(f'name: {names[0]},', f'name: {bad},', 1)
    with pytest.raises(RulesError, match='non-empty text or a number'):
        rules_from_texts(t)


def test_cache_key_tells_apart_a_line_moved_between_rules_files():
    from types import SimpleNamespace
    a = SimpleNamespace(texts={'tags': 'x: 1\nlow: 2\n', 'themes': 'y: 3\n'})
    b = SimpleNamespace(texts={'tags': 'x: 1\n', 'themes': 'low: 2\ny: 3\n'})
    assert _cache_key([], a) != _cache_key([], b)


def test_save_refuses_when_another_session_saved_first(tmp_path):
    from ticket_analysis import DEFAULT_RULES_DIR
    d = tmp_path / 'rules'
    shutil.copytree(DEFAULT_RULES_DIR, d)
    base = load_rules(d)
    save_rules(dict(base.texts), d, 'b1', base_version=base.version)
    with pytest.raises(RulesError, match='now at version b1'):
        save_rules(dict(base.texts), d, 'a1', base_version=base.version)
    assert load_rules(d).version == 'b1'


@pytest.mark.parametrize('bad', ['.', '..', '-x'])
def test_version_must_start_with_a_letter_or_digit(tmp_path, package_rules, bad):
    with pytest.raises(RulesError):
        save_rules(dict(package_rules.texts), tmp_path / 'r', bad)


def test_history_lists_versions_in_number_order(tmp_path):
    for v in ('example-10', 'example-9', 'example-2'):
        (tmp_path / 'history' / v).mkdir(parents=True)
    assert history_versions(tmp_path) == ['example-2', 'example-9', 'example-10']


def test_case_only_versions_never_share_a_history_folder(tmp_path, package_rules):
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'a')
    with pytest.raises(RulesError, match='already the current version'):
        save_rules(dict(package_rules.texts), d, 'A')
    save_rules(dict(package_rules.texts), d, 'b')
    with pytest.raises(RulesError, match='already exists in history'):
        save_rules(dict(package_rules.texts), d, 'A')
    assert "version: 'a'" in history_texts(d, 'a')['themes']


def test_save_refuses_to_overwrite_an_archive(tmp_path, package_rules):
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    (d / 'history' / 'v1').mkdir(parents=True)
    with pytest.raises(RulesError, match='history already holds a version named v1'):
        save_rules(dict(package_rules.texts), d, 'v2')
    assert load_rules(d).version == 'v1'


@pytest.mark.parametrize('log', ['note: x\n', 'a: [\n'])
def test_bad_changelog_stops_the_save_before_any_write(tmp_path, package_rules, log):
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    (d / 'changelog.yaml').write_text(log)
    with pytest.raises(RulesError, match='changelog.yaml'):
        save_rules(dict(package_rules.texts), d, 'v2')
    assert load_rules(d).version == 'v1'
    assert history_versions(d) == []


def test_theme_names_must_be_text(package_rules):
    texts = dict(package_rules.texts)
    first = next(iter(yaml.safe_load(texts['themes'])['category_map']))
    texts['themes'] = texts['themes'].replace(f'{first}:', '2031:', 1)
    with pytest.raises(RulesError, match="2031 is not text"):
        rules_from_texts(texts)


def test_tag_names_must_be_text(package_rules):
    texts = dict(package_rules.texts)
    first = next(iter(yaml.safe_load(texts['tags'])['tags']))
    texts['tags'] = texts['tags'].replace(f'{first}:', 'yes:', 1)
    with pytest.raises(RulesError, match='True is not text'):
        rules_from_texts(texts)


@pytest.mark.parametrize('fail_at', [1, 3])
def test_failed_write_leaves_the_folder_at_the_old_version(tmp_path, package_rules, monkeypatch, fail_at):
    import os
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1', note='first')
    before = {p.name: p.read_bytes() for p in d.glob('*.yaml')}
    calls, real = [], os.replace

    def flaky(a, b):
        calls.append(b)
        if len(calls) == fail_at:
            raise OSError(28, 'No space left on device')
        real(a, b)
    monkeypatch.setattr(R.os, 'replace', flaky)
    with pytest.raises(RulesError, match='still at version v1'):
        save_rules(dict(package_rules.texts), d, 'v2')
    assert {p.name: p.read_bytes() for p in d.glob('*.yaml')} == before
    assert load_rules(d).version == 'v1'
    assert history_versions(d) == []
    assert not list(d.glob('.*.tmp'))


def test_platform_names_are_the_two_the_pipeline_knows(package_rules):
    texts = dict(package_rules.texts)
    texts['themes'] = texts['themes'].replace('- platform: windows', '- platform: Windows', 1)
    with pytest.raises(RulesError, match="'Windows' is not one of mobile, windows"):
        rules_from_texts(texts)


@pytest.mark.parametrize('fail_at', [1, 2])
def test_failed_archive_copy_leaves_live_files_alone(tmp_path, package_rules, monkeypatch, fail_at):
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    before = {p.name: p.read_bytes() for p in d.glob('*.yaml')}
    calls, real = [], shutil.copy2

    def flaky(a, b):
        calls.append(b)
        if len(calls) == fail_at:
            Path(b).write_text('x' * 50)  # a partial copy, as a full disk leaves it
            raise OSError(28, 'No space left on device')
        return real(a, b)
    monkeypatch.setattr(R.shutil, 'copy2', flaky)
    with pytest.raises(RulesError, match='still at version v1'):
        save_rules(dict(package_rules.texts), d, 'v2')
    assert {p.name: p.read_bytes() for p in d.glob('*.yaml')} == before
    assert history_versions(d) == []


def test_save_keeps_file_modes_and_links(tmp_path, package_rules):
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    for p in d.glob('*.yaml'):
        assert p.stat().st_mode & 0o777 == 0o644, p
    (d / 'local').mkdir()
    inside = d / 'local' / 'tags.yaml'
    (d / 'tags.yaml').rename(inside)
    (d / 'tags.yaml').symlink_to(inside)
    (d / 'themes.yaml').chmod(0o664)
    save_rules(dict(package_rules.texts), d, 'v2')
    assert (d / 'tags.yaml').is_symlink() and "version: 'v2'" in inside.read_text()
    assert (d / 'themes.yaml').stat().st_mode & 0o777 == 0o664


@pytest.mark.parametrize('where', ['outside', 'history', 'History'])
def test_save_refuses_links_that_leave_the_folder(tmp_path, package_rules, where):
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v0')
    save_rules(dict(package_rules.texts), d, 'v1')
    if where == 'History' and not (d / 'History').exists():
        pytest.skip('case-sensitive file system')
    target = tmp_path / 'shared_tags.yaml' if where == 'outside' else d / where / 'v0' / 'tags.yaml'
    if where == 'outside':
        (d / 'tags.yaml').rename(target)
    else:
        (d / 'tags.yaml').unlink()
    (d / 'tags.yaml').symlink_to(target)
    before = target.read_bytes()
    with pytest.raises(RulesError, match='is a link to'):
        save_rules(dict(package_rules.texts), d, 'v2')
    assert target.read_bytes() == before


def test_failed_save_without_a_version_keeps_existing_files(tmp_path, package_rules, monkeypatch):
    import os
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    (d / 'themes.yaml').unlink()
    before = {p.name: p.read_bytes() for p in d.glob('*.yaml')}
    calls, real = [], os.replace

    def flaky(a, b):
        calls.append(b)
        if len(calls) == 3:
            raise OSError(28, 'No space left on device')
        real(a, b)
    monkeypatch.setattr(R.os, 'replace', flaky)
    with pytest.raises(RulesError, match='nothing was changed'):
        save_rules(dict(package_rules.texts), d, 'v2')
    assert {p.name: p.read_bytes() for p in d.glob('*.yaml')} == before
    assert not list(d.glob('.save-backup-*'))


def test_failed_rollback_says_what_was_not_put_back(tmp_path, package_rules, monkeypatch):
    import os
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    calls, real = [], os.replace

    def flaky(a, b):
        calls.append(b)
        if len(calls) == 3:
            raise OSError(28, 'No space left on device')
        real(a, b)

    real_copy = R.shutil.copy2

    def no_copy(src, dst, *a, **k):
        # Archiving the old files works; putting them back into the rules folder does not.
        if Path(dst).parent == d:
            raise OSError(13, 'Permission denied')
        return real_copy(src, dst, *a, **k)
    monkeypatch.setattr(R.os, 'replace', flaky)
    monkeypatch.setattr(R.shutil, 'copy2', no_copy)
    with pytest.raises(RulesError, match=r'themes.yaml, tags.yaml could not be put back \(copies of the old ones are in .*v1\)'):
        save_rules(dict(package_rules.texts), d, 'v2')
    monkeypatch.undo()
    assert (d / 'history' / 'v1' / 'themes.yaml').exists()


def test_failed_rollback_of_the_changelog_says_what_it_lists(tmp_path, package_rules, monkeypatch):
    """The old changelog is kept in memory only; the archive has no copy of it to point at."""
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    no_mobile = {k: v for k, v in package_rules.texts.items() if k != 'mobile'}
    real_unlink, real_write = Path.unlink, Path.write_text

    def flaky_unlink(self, missing_ok=False):
        if self.name == 'mobile.yaml' and self.parent == d:
            raise OSError(13, 'Permission denied')
        return real_unlink(self, missing_ok=missing_ok)

    def no_log(self, *a, **k):
        if self.name == 'changelog.yaml':
            raise OSError(13, 'Permission denied')
        return real_write(self, *a, **k)
    monkeypatch.setattr(R.Path, 'unlink', flaky_unlink)
    monkeypatch.setattr(R.Path, 'write_text', no_log)
    with pytest.raises(RulesError) as e:
        save_rules(no_mobile, d, 'v2')
    assert str(e.value).endswith('changelog.yaml could not be put back and lists version v2, which was not saved')
    monkeypatch.undo()
    # The rule files are back at v1, so the archive this save made must not stay to refuse the next one.
    assert not (d / 'history' / 'v1').exists()
    assert save_rules(dict(package_rules.texts), d, 'v3').version == 'v3'


def test_rollback_keeps_an_archive_another_save_made(tmp_path, package_rules, monkeypatch):
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    real = Path.mkdir

    def racing(self, *a, **k):
        if self == d / 'history' / 'v1':
            real(self, parents=True)
            (self / 'themes.yaml').write_text('theirs')
        return real(self, *a, **k)
    monkeypatch.setattr(R.Path, 'mkdir', racing)
    with pytest.raises(RulesError):
        save_rules(dict(package_rules.texts), d, 'v2')
    monkeypatch.undo()
    assert (d / 'history' / 'v1' / 'themes.yaml').read_text() == 'theirs'


@pytest.mark.parametrize('value', ['true', '0', '-1'])
def test_template_thresholds_must_be_positive_whole_numbers(package_rules, value):
    texts = dict(package_rules.texts)
    th = yaml.safe_load(texts['themes'])
    old = f"min_repeat_tickets: {th['template_cleaning']['min_repeat_tickets']}"
    assert old in texts['themes']
    texts['themes'] = texts['themes'].replace(old, f'min_repeat_tickets: {value}')
    with pytest.raises(RulesError, match='min_repeat_tickets'):
        rules_from_texts(texts)


def test_failed_save_removes_a_changelog_it_created(tmp_path, package_rules, monkeypatch):
    from ticket_analysis.pipeline import rules as R
    d = tmp_path / 'rules'
    save_rules(dict(package_rules.texts), d, 'v1')
    (d / 'changelog.yaml').unlink()
    no_mobile = {k: v for k, v in package_rules.texts.items() if k != 'mobile'}
    real = Path.unlink

    def flaky(self, missing_ok=False):
        if self.name == 'mobile.yaml' and self.parent == d:
            raise OSError(13, 'Permission denied')
        return real(self, missing_ok=missing_ok)
    monkeypatch.setattr(R.Path, 'unlink', flaky)
    with pytest.raises(RulesError, match='still at version v1'):
        save_rules(no_mobile, d, 'v2')
    monkeypatch.undo()
    assert not (d / 'changelog.yaml').exists()
    assert load_rules(d).version == 'v1'


def test_rollout_length_is_capped(package_rules):
    texts = dict(package_rules.texts)
    rel = yaml.safe_load(texts['releases'])
    rel['releases'][0]['rollout_business_days'] = 261
    texts['releases'] = yaml.safe_dump(rel, sort_keys=False)
    with pytest.raises(RulesError, match='rollout_business_days must be 1 to 260'):
        rules_from_texts(texts)


def test_drop_patterns_must_be_a_list(package_rules):
    texts = dict(package_rules.texts)
    th = yaml.safe_load(texts['themes'])
    th['template_cleaning']['always_drop_patterns'] = 'Knowledge article'
    texts['themes'] = yaml.safe_dump(th, sort_keys=False)
    with pytest.raises(RulesError, match='always_drop_patterns'):
        rules_from_texts(texts)


@pytest.mark.parametrize('value', [True, 2.9])
def test_rollout_length_must_be_a_whole_number(package_rules, value):
    texts = dict(package_rules.texts)
    rel = yaml.safe_load(texts['releases'])
    rel['releases'][0]['rollout_business_days'] = value
    texts['releases'] = yaml.safe_dump(rel, sort_keys=False)
    with pytest.raises(RulesError, match='rollout_business_days'):
        rules_from_texts(texts)


def _copy_rules(tmp_path):
    from ticket_analysis import DEFAULT_RULES_DIR
    dest = tmp_path / 'rules'
    shutil.copytree(DEFAULT_RULES_DIR, dest, ignore=shutil.ignore_patterns('history', 'changelog.yaml'))
    return dest


def test_non_utf8_rule_file_is_a_rules_error(tmp_path):
    from ticket_analysis.pipeline.rules import RulesError, load_rules
    d = _copy_rules(tmp_path)
    (d / 'tags.yaml').write_bytes((d / 'tags.yaml').read_bytes() + '# caf\xe9\n'.encode('latin-1'))
    with pytest.raises(RulesError, match='UTF-8'):
        load_rules(d)


def test_deeply_nested_rule_file_is_a_rules_error(tmp_path):
    from ticket_analysis.pipeline.rules import RulesError, rules_from_texts
    texts = {n: 'version: x\n' for n in ('themes', 'tags', 'subthemes', 'releases')}
    texts['tags'] = '[' * 20000 + ']' * 20000
    with pytest.raises(RulesError):
        rules_from_texts(texts)


def test_fifo_rule_file_is_refused_without_blocking(tmp_path):
    import os
    from ticket_analysis.pipeline.rules import RulesError, load_rules
    d = _copy_rules(tmp_path)
    (d / 'mobile.yaml').unlink(missing_ok=True)
    os.mkfifo(d / 'mobile.yaml')
    with pytest.raises(RulesError, match='not a regular file'):
        load_rules(d)


def test_oversized_rule_file_is_refused(tmp_path, monkeypatch):
    from ticket_analysis.pipeline import rules
    d = _copy_rules(tmp_path)
    monkeypatch.setattr(rules, 'MAX_RULE_BYTES', 10)
    with pytest.raises(rules.RulesError, match='larger than'):
        rules.load_rules(d)


def test_save_over_unreadable_themes_names_the_file(tmp_path):
    from ticket_analysis.pipeline.rules import save_rules
    d = _copy_rules(tmp_path)
    texts = {p.stem: p.read_text() for p in d.glob('*.yaml')}
    (d / 'themes.yaml').write_text('- just\n- a list\n')
    with pytest.raises(RulesError, match='themes.yaml in the rules folder is not a mapping of settings'):
        save_rules(texts, d, 'next-1')
    (d / 'themes.yaml').write_text('version: [1\n')
    with pytest.raises(RulesError, match=r'(?s)themes.yaml in the rules folder cannot be read \(.*line 2'):
        save_rules(texts, d, 'next-1')


@pytest.mark.parametrize('file, where', [
    ('themes', 'platform[1].categories'),
    ('mobile', 'mobile.yaml category_map.'),
])
def test_category_lists_written_as_text_are_refused(file, where):
    from ticket_analysis import DEFAULT_RULES_DIR
    texts = dict(load_rules(DEFAULT_RULES_DIR).texts)  # the example rules have no mobile.yaml
    doc = yaml.safe_load(texts[file])
    if file == 'themes':
        doc['platform'][1]['categories'] = 'Windows OS'
    else:
        theme = next(iter(doc['category_map']))
        doc['category_map'][theme] = 'Mobile Enrollment'
    texts[file] = yaml.safe_dump(doc, sort_keys=False)
    with pytest.raises(RulesError, match=re.escape(where)):
        rules_from_texts(texts)


def test_numeric_category_matches_text_category():
    from ticket_analysis.pipeline.classify import PlatformClassifier, ThemeClassifier
    assert PlatformClassifier([{'platform': 'windows', 'categories': [365]}])('', '365', '') == 'windows'
    assert ThemeClassifier({'Office': [365]}, [''], [], 'Other')('365', '', '') == ('Office', 'category')


def test_repeated_key_in_a_rule_file_is_refused(example_rules):
    texts = dict(example_rules.texts)
    first = next(line for line in texts['tags'].splitlines() if line.startswith('  ') and ':' in line)
    texts['tags'] = texts['tags'].replace(first, first + '\n' + first, 1)
    with pytest.raises(RulesError, match='appears more than once'):
        rules_from_texts(texts)


def test_tag_pattern_matching_empty_text_is_refused(example_rules):
    texts = dict(example_rules.texts)
    doc = yaml.safe_load(texts['tags'])
    name = next(iter(doc['tags']))
    doc['tags'][name] = doc['tags'][name] + '|'
    texts['tags'] = yaml.safe_dump(doc, sort_keys=False)
    with pytest.raises(RulesError, match='matches empty text'):
        rules_from_texts(texts)


def test_preview_shows_a_tag_that_moves_with_the_same_count(analyzed, package_rules):
    out, _ = analyzed
    df = add_repeat_flags(out)
    tagged = df.index[df['tags'].map(len) > 0][0]
    tag = df.at[tagged, 'tags'][0]
    plain = df.index[df['tags'].map(len) == 0][0]
    # The loaded frame carries the tag on another ticket; the draft (the same rules) puts it back.
    df.at[tagged, 'tags'] = [t for t in df.at[tagged, 'tags'] if t != tag]
    df.at[plain, 'tags'] = [tag]
    *_, tag_delta, _ = preview(df, package_rules.texts)
    row = tag_delta.set_index('tag').loc[tag]
    assert row['change'] == 0
    assert row['tickets_gaining'] == 1 and row['tickets_losing'] == 1


@pytest.mark.parametrize('value', ["Work notes", "[Work Notes, Additional Comments]", "[Resolution]"])
def test_template_applies_to_must_name_text_fields(example_rules, value):
    texts = dict(example_rules.texts)
    texts['themes'] = re.sub(r'applies_to: \[[^\]]*\]', f'applies_to: {value}', texts['themes'], count=1)
    assert texts['themes'] != example_rules.texts['themes']
    with pytest.raises(RulesError, match='applies_to'):
        rules_from_texts(texts)


def test_template_cleaning_only_touches_applies_to_fields(example_rules, raw):
    from ticket_analysis.pipeline.load import normalize
    from ticket_analysis.pipeline.run import analyze
    texts = dict(example_rules.texts)
    texts['themes'] = re.sub(r'applies_to: \[[^\]]*\]', 'applies_to: [Work notes]', texts['themes'], count=1)
    df = normalize(raw.head(50))
    out, _ = analyze(df, rules_from_texts(texts))
    assert list(out['clean_comments']) == list(df['Additional comments'].astype(str))


def test_history_lists_a_version_with_a_superscript_digit(tmp_path):
    from ticket_analysis.pipeline.rules import history_versions
    for v in ('1²', 'example-10', 'example-9'):
        (tmp_path / 'history' / v).mkdir(parents=True)
    assert history_versions(tmp_path) == ['1²', 'example-9', 'example-10']


@pytest.mark.parametrize('old, new, message', [
    ('    suggest:', '   suggest:', "('suggest: >-'): the line is indented differently from the lines around it"),
    ('    suggest:', '\tsuggest:', "('suggest: >-'): the line has a tab; YAML indents with spaces only"),
])
def test_yaml_mistakes_name_the_line_and_what_to_change(package_rules, old, new, message):
    """The parser named the start of the enclosing block (line 29) before the line at fault."""
    t = dict(package_rules.texts)
    line = t['playbook'][:t['playbook'].index(old)].count('\n') + 1
    t['playbook'] = t['playbook'].replace(old, new, 1)
    with pytest.raises(RulesError, match=re.escape(f'playbook.yaml line {line} {message}')):
        rules_from_texts(t)


@pytest.mark.parametrize('name, old, new, message', [
    ('releases', 'releases:\n', 'releases:\n  - {name: Profile 10.2.3.4 rollout, start: 2031-03-03, '
     'rollout_business_days: 5}\n', "releases.yaml releases[0]: the release name 'Profile 10.2.3.4 rollout' would "
     "stop the findings report and the snapshot: '10.2.3.4' reads as an IP address"),
    ('tags', 'tags:\n', "tags:\n  ISO-27001: 'iso'\n", "the tag name 'ISO-27001' would stop the findings report"),
])
def test_names_the_export_check_would_refuse_are_refused_at_save(package_rules, name, old, new, message):
    """A release named like this loaded, ranked and charted, and then stopped the findings report."""
    t = dict(package_rules.texts)
    t[name] = t[name].replace(old, new, 1)
    with pytest.raises(RulesError, match=re.escape(message)):
        rules_from_texts(t)


def test_history_notes_give_the_date_and_note_of_each_version(tmp_path):
    from ticket_analysis.pipeline.rules import history_notes
    (tmp_path / 'changelog.yaml').write_text("- {version: v2, saved: '2031-01-02T10:00:00', note: 'Split\n  VPN'}\n")
    assert history_notes(tmp_path) == {'v2': ('2031-01-02', 'Split VPN')}
    (tmp_path / 'changelog.yaml').write_text('[unclosed')
    assert history_notes(tmp_path) == {}


def test_the_classifier_says_which_keyword_rule_matched():
    c = ThemeClassifier({'A': ['Cat A']}, [''], [{'theme': 'X', 'pattern': 'foo'}, {'theme': 'Y', 'pattern': 'bar'}],
                        'U')
    assert c.match('Cat A', 'bar', '') == ('A', 'category', 0)
    assert c.match('', 'foo bar', '') == ('X', 'keyword-short', 1)
    assert c.match('', 'nothing', 'bar here') == ('Y', 'keyword-long', 2)
    assert c.match('', 'zzz', '') == ('U', 'none', 0)
    assert c('', 'nothing', 'bar here') == ('Y', 'keyword-long')


def test_every_keyword_classified_ticket_names_its_rule(analyzed, package_rules):
    df = analyzed[0]
    rules = package_rules.themes['keyword_rules']
    kw = df['theme_basis'].str.startswith('keyword')
    assert (df.loc[kw, 'theme_rule'] > 0).all() and (df.loc[~kw, 'theme_rule'] == 0).all()
    assert (df.loc[kw, 'theme'] == [rules[n - 1]['theme'] for n in df.loc[kw, 'theme_rule']]).all()


def test_the_keyword_list_is_replaced_and_the_comments_stay(package_rules):
    from ticket_analysis.pipeline.rules import comments_in_list, replace_list
    text = package_rules.texts['themes']
    th = yaml.safe_load(text)
    new = [{'theme': 'Backup', 'pattern': r'(?i)\bnew rule\b'}] + th['keyword_rules'][::-1]
    out = replace_list(text, 'keyword_rules', new)
    def comments(t):
        return [ln for ln in t.splitlines() if ln.lstrip().startswith('#')]
    assert comments(out) == comments(text)
    got = yaml.safe_load(out)
    assert got['keyword_rules'] == new
    assert {k: v for k, v in got.items() if k != 'keyword_rules'} == {k: v for k, v in th.items()
                                                                      if k != 'keyword_rules'}
    # One line in flow style, emptied; a file without the list cannot be edited in place.
    assert yaml.safe_load(replace_list('a: 1\nkeyword_rules: [{theme: X, pattern: y}]  # one\nb: 2\n',
                                       'keyword_rules', [])) == {'a': 1, 'keyword_rules': [], 'b': 2}
    assert replace_list('a: 1\n', 'keyword_rules', []) is None
    assert comments_in_list('keyword_rules:\n  # first\n  - {theme: X, pattern: y}\n  # between\n'
                            '  - {theme: Z, pattern: w}\n# next key\nb: 1\n', 'keyword_rules') == 1


def test_a_release_is_added_as_one_more_line(package_rules):
    import datetime as dt

    from ticket_analysis.pipeline.rules import append_to_list
    text = package_rules.texts['releases']
    entry = {'name': 'Custom change', 'start': dt.date(2031, 10, 6), 'rollout_business_days': 5}
    out = append_to_list(text, 'releases', entry)
    assert [ln for ln in out.splitlines() if ln not in text.splitlines()] == [
        '  - {name: Custom change, start: 2031-10-06, rollout_business_days: 5}']
    assert rules_from_texts(dict(package_rules.texts, releases=out)).release_list[-1]['name'] == 'Custom change'
    assert append_to_list('version: x\n', 'releases', entry) is None
