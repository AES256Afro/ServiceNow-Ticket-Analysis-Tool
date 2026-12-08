"""Hand-written service-desk titles with the theme a reader would give them, run against the active rules.

The synthetic export never uses most of these words, so a keyword change can pass every other test and still
misfile real tickets. Each sweep that found a misfiled title added it here.

The cases encode what the example rules promise. Rules written for another organization use other themes, so
the module skips unless the active rules version starts with "example".

To extend: add one tuple per line to the list that states the expectation. A keyword that must stop matching
inside another word or phrase goes in THEME_IS_NOT next to a title that holds it.
"""
import pytest

from ticket_analysis import DEFAULT_RULES_DIR
from ticket_analysis.pipeline.rules import load_rules
from ticket_analysis.pipeline.tags import Tagger
from ticket_analysis.tests.conftest import classify_one

if not str(load_rules(DEFAULT_RULES_DIR).version).startswith('example'):
    pytest.skip('the corpus encodes the example rules', allow_module_level=True)

FOLLOW_UP = 'Ticket follow-up & admin'
HARDWARE = 'Hardware, peripherals & refresh'
LOCKOUT = 'Account lockout & password reset'
PRINTING = 'Printing (Mac side)'
NETWORK = 'Network access: Wi-Fi, NAC & VPN'
M365 = 'Microsoft 365 apps on Mac'
UPDATES = 'macOS updates & compliance'
SMART_CARD = 'Smart card login & exemptions'

# (short description, description, theme it must get)
THEME_IS = [
    ("What's the status on my ticket?", '', FOLLOW_UP),
    ('Can I get a status on INC0012345', '', FOLLOW_UP),
    ('Checking status - INC0012345', '', FOLLOW_UP),
    ('Laptop replacement status', '', FOLLOW_UP),
    ('Request for status', '', FOLLOW_UP),
    ('Status of my ticket?', '', FOLLOW_UP),
    ('Status?', '', FOLLOW_UP),
    ('Any updates on my ticket?', '', FOLLOW_UP),
    ('Any update on INC0012345', '', FOLLOW_UP),
    ('Ticket status', '', FOLLOW_UP),
    ('status check please', '', FOLLOW_UP),
    ('Need status for my hardware request', '', FOLLOW_UP),
    ('Any updates?', '', FOLLOW_UP),
    ('Laptop not charging when docked', '', HARDWARE),
    ('Displays go black when undocked', '', HARDWARE),
    ('Mac freezes after undocking', '', HARDWARE),
    ('Dock not charging laptop', '', HARDWARE),
    ('Two screens flicker', '', HARDWARE),
    ('Laptop refreshed last week', '', HARDWARE),
    ('External monitor flickers', '', HARDWARE),
    ('Docking station in office not charging', '', HARDWARE),
    ('Home office monitor not detected', '', HARDWARE),
    ('Status light blinking on dock', '', HARDWARE),
    ('Need status of my battery health', '', HARDWARE),
    ('Status of the battery is low', '', HARDWARE),
    ('Memory card reader not working', '', HARDWARE),
    ('Camera card reader not detected', '', HARDWARE),
    ('Cannot log in to Mac', '', LOCKOUT),
    ('Cannot log into Mac', '', LOCKOUT),
    ('Logins failing', '', LOCKOUT),
    ('Stuck at loginwindow', '', LOCKOUT),
    ('Mac hangs on loginwindow after restart', '', LOCKOUT),
    ('Stuck at login screen after restart', '', LOCKOUT),
    ('Login screen frozen', '', LOCKOUT),
    ('Lock screen will not accept password', '', LOCKOUT),
    ('Updated my password and now locked out', '', LOCKOUT),
    ('Password updated, cannot log in to Mac', '', LOCKOUT),
    ('Printer offline', '', PRINTING),
    ('Cannot reprint document', '', PRINTING),
    ('HP ePrint not working', '', PRINTING),
    ('Network printer offline', '', PRINTING),
    ('Printer not on network', '', PRINTING),
    ('Office printer offline', '', PRINTING),
    ('Printer in the office not printing', '', PRINTING),
    ('Hardwired connection drops', '', NETWORK),
    ('Wi-Fi keeps dropping', '', NETWORK),
    ('Wi-Fi not working in office', '', NETWORK),
    ('Back in the office, VPN will not connect', '', NETWORK),
    ('The status icon for Wi-Fi is missing', '', NETWORK),
    ('Patch cable needed for desk', '', NETWORK),
    ('Patch panel port dead at my desk', '', NETWORK),
    ('Signed into Teams but blank', '', M365),
    ('Excel crashes on open', '', M365),
    ("Excel's ribbon is blank", '', M365),
    ('Office365 sign-in loops', '', M365),
    ('Office 365 activation fails', '', M365),
    ('Set the status in Teams', '', M365),
    ('macOS update stalled at 50%', '', UPDATES),
    ("Mac won't install any updates", '', UPDATES),
    ("Haven't received any updates in months", '', UPDATES),
    ('macOS patch pending', '', UPDATES),
]

# (short description, description, theme it must not get)
THEME_IS_NOT = [
    ('Error dialog in Finder when copying files', '', LOCKOUT),
    ('Catalog in Self Service empty', '', LOCKOUT),
    ('Code signing tool fails', '', LOCKOUT),
    ('Accounting app crashes', '', LOCKOUT),
    ('Accounts payable share will not mount', '', LOCKOUT),
    ('Cannot open Docker', '', HARDWARE),
    ('Monitoring agent using high CPU', '', HARDWARE),
    ('Fan very loud', 'Checked Activity Monitor, nothing obvious', HARDWARE),
    ('Screen sharing not working in Zoom', '', HARDWARE),
    ('Screen-sharing broken in Zoom', '', HARDWARE),
    ('Zoom keeps asking to refresh token', '', HARDWARE),
    ('Touch ID fingerprint not recognised', '', PRINTING),
    ('Blueprint software not opening', '', PRINTING),
    ('Laptop dispatch for new hire', '', UPDATES),
    ('Update display name in directory', '', UPDATES),
    ('Display name update needed', '', UPDATES),
    ('Updated phone number in directory', '', UPDATES),
    ('Mac fan loud', 'checked battery status', FOLLOW_UP),
    ('Fan loud', 'Status: user reports beachball', FOLLOW_UP),
    ('FileVault status shows Off', '', FOLLOW_UP),
    ('Checking status of the battery', '', FOLLOW_UP),
    ('Status bar missing in Finder', '', FOLLOW_UP),
    ('Check the status light on my monitor', '', FOLLOW_UP),
    ('SD card reader not reading camera card', '', SMART_CARD),
    ('Slack notification badge not clearing', '', SMART_CARD),
    ('Pin Outlook to the dock', '', SMART_CARD),
    ('How do I pin Teams to my dock', '', SMART_CARD),
    ('Wired headphones not detected', '', NETWORK),
    ('Excellent support, laptop slow', '', M365),
    ('Officer laptop running slow', '', M365),
    ('Offices moved, laptop slow', '', M365),
    ('OfficeJet will not print', '', M365),
]

# (short description, description, sub-theme it must get)
SUBTHEME_IS = [
    ('FileVault asks for recovery key after I updated to Sonoma', '', 'Linked to macOS update'),
    ('FileVault recovery key needed after macOS updated', '', 'Linked to macOS update'),
    ('Mac updated overnight, FileVault password no longer works', '', 'Linked to macOS update'),
    ('External monitor refresh rate stuck at 30Hz', '', 'Docks / monitors / peripherals'),
]

# (short description, description, sub-theme it must not get)
SUBTHEME_IS_NOT = [
    ('FileVault asks for old password', 'I updated my network password yesterday and FileVault wants the old one',
     'Linked to macOS update'),
]

# (close note, tag, whether it must be present)
TAGS = [
    ('Technician repaired the hinge and returned the laptop.', 'smartcard_pairing', False),
    ('Re-paired the smart card with the unpair tool.', 'smartcard_pairing', True),
    ("Repaired the user's smart card.", 'smartcard_pairing', True),
    ('Ran sc_auth unpair and repaired.', 'smartcard_pairing', True),
    ('repaired CAC', 'smartcard_pairing', True),
    ('Disk unlocked with the FileVault recovery key.', 'account_unlock', False),
    ('Unlocked FileVault with personal recovery key.', 'account_unlock', False),
    ("User's disk was unlocked using recovery key.", 'account_unlock', False),
    ('Unlocked keychain and reset password.', 'account_unlock', False),
    ('Reinstated the default Dock layout.', 'account_unlock', False),
    ('Unlocked the account.', 'account_unlock', True),
    ('Account reinstated after training completion.', 'account_unlock', True),
    ("Reinstated the user's account.", 'account_unlock', True),
    ('Reinstated AD account.', 'account_unlock', True),
]

# (short description, description, mobile theme it must get)
MOBILE_IS = [
    ('Phone stuck on enrolment after chat with support', '', 'Enrollment'),
    ('Teams chat not syncing', '', 'Mail & chat apps'),
    ('Phone flagged as jailbroken', '', 'Compliance'),
]


@pytest.mark.parametrize('short, desc, theme', THEME_IS)
def test_title_gets_its_theme(package_rules, short, desc, theme):
    assert classify_one(package_rules, short, desc)['theme'] == theme


@pytest.mark.parametrize('short, desc, theme', THEME_IS_NOT)
def test_keyword_inside_another_word_or_phrase_does_not_decide(package_rules, short, desc, theme):
    assert classify_one(package_rules, short, desc)['theme'] != theme


@pytest.mark.parametrize('short, desc, subtheme', SUBTHEME_IS)
def test_title_gets_its_subtheme(package_rules, short, desc, subtheme):
    assert classify_one(package_rules, short, desc)['subtheme'] == subtheme


@pytest.mark.parametrize('short, desc, subtheme', SUBTHEME_IS_NOT)
def test_title_does_not_get_subtheme(package_rules, short, desc, subtheme):
    assert classify_one(package_rules, short, desc)['subtheme'] != subtheme


@pytest.mark.parametrize('note, tag, present', TAGS)
def test_resolution_tag_needs_its_subject(package_rules, note, tag, present):
    assert (tag in Tagger(package_rules.tags)(note)[0]) is present


@pytest.mark.parametrize('short, desc, theme', MOBILE_IS)
def test_mobile_title_gets_its_theme(package_rules, short, desc, theme):
    assert classify_one(package_rules, short, desc, category='Mobile MDM', model='iPhone 15')['mobile_theme'] == theme
