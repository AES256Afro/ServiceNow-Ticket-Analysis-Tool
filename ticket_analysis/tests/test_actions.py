"""The action log (local/actions.yaml) and the effect measured after each action went live."""
import datetime as dt
import io

import openpyxl
import pandas as pd
import pytest
import yaml

from ticket_analysis.__main__ import main
from ticket_analysis.export.common import ExportContext
from ticket_analysis.export.findings import findings_report
from ticket_analysis.export.static_html import build_snapshot
from ticket_analysis.export.workbook import build_workbook
from ticket_analysis.pipeline import actions as A
from ticket_analysis.pipeline import metrics as M
from ticket_analysis.pipeline.releases import coverage

from .conftest import APP_TIMEOUT, app_screen

FILEVAULT = 'FileVault recovery & password sync'


def _action(**kw):
    return A.normal({'title': 'Self Service item linked from the FileVault notice', 'theme': FILEVAULT,
                     'date': '2031-09-01', 'status': 'done', 'owner': 'Mac engineering', **kw})


@pytest.fixture(scope='module')
def mac(analyzed):
    out = analyzed[0]
    return out[out['platform'] == 'macOS']


def test_the_log_round_trips_numbers_new_entries_and_refuses_what_an_export_would(tmp_path):
    assert A.read() == []
    A.add(_action())
    A.add(_action(title='Recovery key escrow checked', status='planned', subtheme='Key escrow', tag='reimage'))
    got = A.read()
    assert [a['id'] for a in got] == [1, 2] and got[1]['subtheme'] == 'Key escrow'
    assert got[0]['date'] == dt.date(2031, 9, 1) and got[0]['owner'] == 'Mac engineering'
    assert yaml.safe_load(A.ACTIONS_FILE.read_text())[0]['date'] == '2031-09-01'
    with pytest.raises(A.ActionError, match=r"action 3 \(Call jane.doe@example.com\): the title would stop the "
                                            r"findings report"):
        A.add(_action(title='Call jane.doe@example.com'))
    with pytest.raises(A.ActionError, match='name the theme it targets; status must be one of planned, in progress, '
                                            "done, dropped, got 'finished'; give the day it went live"):
        A.add(_action(theme='', status='finished', date='soon'))
    assert len(A.read()) == 2
    A.ACTIONS_FILE.write_text('title: not a list\n')
    with pytest.raises(A.ActionError, match='is not a list of actions'):
        A.read()


def test_every_change_to_the_log_is_kept_with_who_and_when():
    # The log keeps only the latest state; a status change or a deletion left no trace.
    import getpass
    A.add(_action(status='planned'))
    A.add(_action(title='Recovery key escrow checked', subtheme='Key escrow'))
    A.set_status(1, 'done')
    A.write([a for a in A.read() if a['id'] != 2])
    A.add(_action(title='Printer driver package refreshed', theme='Printing (Mac side)'))
    lines = A.history_file().read_text(encoding='utf-8').splitlines()
    events = [x.split(': ', 1)[1] for x in lines]
    assert events == ['added 1 (Self Service item linked from the FileVault notice)',
                      'added 2 (Recovery key escrow checked)',
                      'changed 1 (Self Service item linked from the FileVault notice): status planned to done',
                      'deleted 2 (Recovery key escrow checked)',
                      'added 3 (Printer driver package refreshed)']
    assert all(f' {getpass.getuser()}' in x.split(': ', 1)[0] for x in lines)
    # A deleted ID is not given out again, so the history names one action per ID.
    first, new = A.read()
    assert new['id'] == 3 and first['logged'] and first['changed'] >= first['logged']


def test_an_action_whose_target_no_ticket_has_says_so(mac):
    ranges = coverage(mac)
    renamed = A.effect(mac, _action(theme='FileVault & passwords'), ranges)
    assert renamed['verdict'] == 'no target' and renamed['text'].startswith(
        'No target: none of the Mac tickets it is measured on has the theme FileVault & passwords.')
    assert A.effect(mac, _action(subtheme='Gone'), ranges)['text'].startswith(
        f'No target: none of the Mac tickets it is measured on has the sub-theme Gone under {FILEVAULT}.')
    assert 'has the tag no such tag' in A.effect(mac, _action(tag='no_such_tag'), ranges)['text']
    assert A.effect(mac, _action(), ranges)['verdict'] != 'no target'


def test_an_action_after_which_tickets_fell_is_measured_as_fewer(mac):
    ranges = coverage(mac)
    a = _action()
    same = A.effect(mac, a, ranges)
    assert same['verdict'] == 'no clear change' and same['days_before'] == same['days_after'] == 56
    later = A.targets(mac, a) & (mac['Created'] >= pd.Timestamp('2031-09-06'))
    fewer = mac.drop(index=mac[later].sample(frac=0.6, random_state=1).index)
    got = A.effect(fewer, a, ranges)
    assert got['verdict'] == 'fewer' and got['expected'] == same['expected']
    assert got['text'] == (f'{-got["change"]:.0%} fewer than expected: {got["observed"]} tickets in 56 days from '
                           f'2031-09-06, against {got["expected"]:,.0f} expected, more than chance explains.')
    # Every Mac ticket halved after go-live: the target's halving is what the others did too.
    after = mac['Created'] >= pd.Timestamp('2031-09-06')
    quiet = mac.drop(index=mac[after].sample(frac=0.5, random_state=2).index)
    assert A.effect(quiet, a, ranges)['verdict'] == 'no clear change'


@pytest.mark.parametrize('kw, verdict, text', [
    ({'status': 'planned'}, 'not measured', 'Not measured: the effect is measured once the status is done.'),
    ({'date': '2031-12-20'}, 'too early', 'Too early: 7 loaded days from 2031-12-25 (5 days after go-live); 14 are '
                                          'needed.'),
    ({'date': '2031-01-10'}, 'no data', 'Not measured: the loaded files hold 4 of the 56 days before 2031-01-10; 14 '
                                        'are needed.'),
])
def test_an_action_is_not_measured_without_the_days_to_measure_it(mac, kw, verdict, text):
    got = A.effect(mac, _action(**kw), coverage(mac))
    assert (got['verdict'], got['text']) == (verdict, text)


def test_targets_and_the_share_of_tickets_actions_cover(mac):
    a = _action(subtheme='Recovery key', tag='filevault_recovery')
    # The tag as the app shows tags, not as tags.yaml stores it.
    assert A.target(a) == f'{FILEVAULT} / Recovery key (tag filevault recovery)'
    hit = A.targets(mac, a)
    assert hit.sum() == ((mac['theme'] == FILEVAULT) & (mac['subtheme'] == 'Recovery key')
                         & mac['tags'].map(lambda t: 'filevault_recovery' in t)).sum()
    both = [_action(), _action(subtheme='Recovery key'), _action(theme='Backup', status='dropped')]
    n = (mac['theme'] == FILEVAULT).sum()
    assert A.coverage_note(mac, both) == (f'Logged actions other than dropped ones (2) target {n:,} of the '
                                          f'{len(mac):,} Mac tickets in the window ({n / len(mac):.0%}), each ticket '
                                          'counted once.')
    assert A.applies_to(_action(), {'theme': FILEVAULT, 'subtheme': 'Recovery key'})
    assert not A.applies_to(_action(subtheme='Other'), {'theme': FILEVAULT, 'subtheme': 'Recovery key'})


def test_the_exports_carry_the_log_and_the_snapshot_leaves_the_owner_out(analyzed, package_rules):
    out, info = analyzed
    logged = [_action(), _action(title='Printer driver package refreshed', theme='Printing (Mac side)',
                                 status='planned', owner='Print team')]
    ctx = ExportContext.build(M.add_repeat_flags(out), info, package_rules, '2031-07-05', '2031-12-31',
                              actions=logged)
    doc = findings_report(ctx)
    assert '## Actions logged' in doc and '| 1 | Self Service item linked from the FileVault notice | ' in doc
    assert '| planned | Print team | 2031-09-01 | Not measured: the effect is measured once the status is done. |' \
        in doc and A.METHOD in doc
    html = build_snapshot(ctx)
    assert '<h2 id="actions">Actions logged</h2>' in html and 'Print team' not in html and 'Mac engineering' not in html
    sheet = openpyxl.load_workbook(io.BytesIO(build_workbook(ctx)))['Actions']
    assert [c.value for c in sheet[1]] == ['id', 'action', 'target', 'status', 'owner', 'live', 'effect']
    plain = ExportContext.build(M.add_repeat_flags(out), info, package_rules, '2031-07-05', '2031-12-31')
    assert 'Actions logged' not in findings_report(plain) + build_snapshot(plain)


def test_cli_reads_the_action_log(tmp_path):
    A.write([_action()])
    target = tmp_path / 'f.md'
    assert main(['findings', '--export', 'synthetic_data/synthetic_export.xlsx', '--out', str(target),
                 '--last-days', '180']) == 0
    assert '| 1 | Self Service item linked from the FileVault notice |' in target.read_text(encoding='utf-8')


def test_an_action_logged_on_a_focus_card_shows_on_the_card_and_in_the_log():
    from streamlit.testing.v1 import AppTest

    from ticket_analysis.app.state import md
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    head = next(m.value for m in at.markdown if m.value.startswith('#### ') and 'FileVault' in m.value)
    i = int(head.removeprefix('#### ').split('.')[0]) - 1
    # A refused entry (no title) keeps what was typed.
    [t for t in at.text_input if t.label == 'Owner (team)'][i].input('Mac engineering')
    [t for t in at.text_area if t.label == 'Note'][i].input('Typed before the title')
    [b for b in at.button if b.label == 'Log action'][i].click()
    at.run()
    assert at.error and not A.read()
    assert [t for t in at.text_area if t.label == 'Note'][i].value == 'Typed before the title'
    # One form per card, in card order.
    [t for t in at.text_input if t.label == 'What was done'][i].input(
        'Self Service item linked from the FileVault notice')
    [t for t in at.text_input if t.label == 'Owner (team)'][i].input('Mac engineering')
    [d for d in at.date_input if d.label == 'Live on (or planned for)'][i].set_value(dt.date(2031, 9, 1))
    [s for s in at.selectbox if s.label == 'Status'][i].set_value('done')
    [b for b in at.button if b.label == 'Log action'][i].click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    got, = A.read()
    assert (got['theme'], got['status'], got['date']) == (FILEVAULT, 'done', dt.date(2031, 9, 1))
    assert any(t.value.startswith('Action logged for FileVault') for t in at.toast)
    line, = [m.value for m in at.markdown if m.value.startswith(':material/task_alt:')]
    assert line.startswith(':material/task_alt: **Action logged:** '
                           + md('Self Service item linked from the FileVault notice')
                           + f' ({md("Mac engineering, live 2031-09-01")}). ' + md('No clear change: 92 tickets'))
    assert 'Actions logged (1)' in [e.label for e in at.expander]
    # Saved, the form is empty again.
    assert [t for t in at.text_input if t.label == 'What was done'][i].value == ''
    # The status beside the line is saved when changed, without the table at the bottom.
    status = next(s for s in at.selectbox if s.key and s.key.startswith('fo_status_'))
    # Its screen-reader name says whose status it is.
    assert status.label == 'Status of Self Service item linked from the FileVault notice'
    assert status.value == 'done'
    status.select('in progress').run()
    assert not at.exception, [e.value for e in at.exception]
    assert A.read()[0]['status'] == 'in progress'
    assert next(s for s in at.selectbox if s.key and s.key.startswith('fo_status_')).value == 'in progress'
    assert any(t.value == md('Self Service item linked from the FileVault notice') + ': status set to in progress.'
               for t in at.toast)
    at.button(key='fo_act_open').click().run()
    assert at.session_state['drill'] == {'theme': FILEVAULT, 'platform': 'macOS'}


def test_an_actions_open_takes_its_tag_as_its_target_count_does(mac):
    from streamlit.testing.v1 import AppTest
    A.write([_action(tag='filevault_recovery')])
    at = AppTest.from_function(app_screen, args=('focus',), default_timeout=APP_TIMEOUT)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    at.button(key='fo_act_open').click().run()
    # The explorer lists what A.targets counts: the theme's tickets with the tag, not all of the theme's.
    assert at.session_state['drill'] == {'theme': FILEVAULT, 'tag': 'filevault_recovery', 'platform': 'macOS'}
