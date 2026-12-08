"""Generate a fully synthetic ITSM incident export for building and testing the
ticket analysis tool. Every value is invented. Dates are in the fictional year 2031.

Usage:  python generate_synthetic_export.py [--rows 6000] [--seed 7] [--out .]
        The bundled files are seed 7. Another seed or row count with --out pointing at synthetic_data/
        replaces them, and the tests and reference results expect the bundled ones.
Writes: synthetic_export.xlsx       (17 columns, same layout as a real export)
        ground_truth.csv            (true platform, device, theme, sub-theme, tags)
        expected_results.json       (counts derived from ground truth, planted surges)
"""
import argparse, json, os, random, datetime as dt
from collections import Counter
import pandas as pd

COLUMNS = ['Asset','Number','Created','Location','Short description','Description','State','State reason',
           'Additional comments','Work notes','Category','Category 3','Assignment Group','Close notes',
           'Time to first escalation','Reassignment count','Reopen count']
GENERIC = ['MacOS','Other','Walk-up Visit','Request for Information','Performance Issue']
SITES = [f'Site {c}' for c in 'ABCDEFGH']; SITE_W = [24,19,13,12,11,10,6,5]
TECHS = [f'Tech {i:02d}' for i in range(1,41)]
TEMPLATE_BLOCK = ['0000000000000001 - DO NOT DELETE','Contact established. Work in progress.','Troubleshooting Process: KB9000001',
                  '1.  Gather Information','2.  Clarify the Situation','3.  List possible causes','4.  Isolate the problem','5.  Repair the problem']
# Release events planted in the data: (name, start date, business days, extra tickets per business day by theme)
RELEASES = [
  ('Release Alpha', '2031-02-11', 8, {'filevault': 3, 'updates': 5}),
  ('Release Bravo', '2031-05-13', 9, {'filevault': 7, 'updates': 6, 'keychain': 3}),
  ('Configuration Change Charlie', '2031-11-04', 7, {'filevault': 4, 'account': 2}),
]
# theme key: (display name, weight, specific categories, generic share, escalation prob, subthemes)
# subtheme: (name, weight, short descriptions, descriptions, outcomes[(close note, tags)])
T = {
 'smartcard': ('Smart card login & exemptions', 8, ['Smart Card Reader','Smart Card Exemption','Smart Card Login'], 0.15, 0.45, [
   ('Temporary exemption request', 25, ['Smart card exemption - temporary request','Temporary smart card exemption'], ['User left their badge at home and needs a temporary smart card exemption.'], [('Granted exemption.', ['exemption_granted']), ('Exemption applied; waiting on MDM commands to show as pending.', ['exemption_granted','mdm_policy_wait'])]),
   ('Card reader failure', 25, ['Customer needs a replacement card reader','External card reader not working'], ['The USB-C card reader is not detected.'], [('Replaced the card reader with a new USB-C reader. User can log in.', ['reader_replaced']), ('Connector broken off; replaced card reader.', ['reader_replaced'])]),
   ('PIN or card not recognized', 20, ['Badge PIN not accepted at login','Cannot log in with smart card'], ['Login window shakes when the PIN is entered.'], [('Re-paired the smart card and user logged in.', ['smartcard_pairing']), ('Ran the unpair tool, reset local password, re-paired card.', ['smartcard_pairing','local_admin_reset'])]),
   ('Login fails after badge update', 35, ['Cannot log in after badge update','New badge, cannot log in to Mac'], ['User received a new badge with new certificates and the Mac no longer accepts it.'], [('Renamed keychain folder to Keychains_old, re-paired the new badge.', ['keychain_reset','smartcard_pairing','badge_update'])]),
 ]),
 'm365': ('Microsoft 365 apps on Mac', 12, ['Email Client','Chat and Meetings','Cloud File Sync','Office Apps'], 0.08, 0.6, [
   ('Outlook', 15, ['Outlook not syncing','Outlook will not launch','Emails stuck in outbox'], ['Outlook for Mac stopped sending mail this morning.'], [('Rebuilt the Outlook profile.', []), ('Wiped keychains and signed back in; apps authenticate again.', ['keychain_reset']), ('Related known problem PRB9000001 closed; vendor rolled back change.', ['known_problem'])]),
   ('Teams', 15, ['Teams audio dropping','Teams not signing in'], ['Teams keeps asking the user to sign in.'], [('Reset SSO and reinstalled Teams from Self Service.', ['self_service_fix'])]),
   ('OneDrive / SharePoint', 15, ['OneDrive not syncing','SharePoint access denied'], ['Files are not syncing to the Mac.'], [('Reset OneDrive sync client.', [])]),
   ('Office apps', 30, ['Word crashes on open','Excel will not activate'], ['Office app fails to launch.'], [('Reinstalled Office from Self Service.', ['self_service_fix'])]),
   ('Compliance bot message', 20, ['Received a chat message about the compliance agent','Bot says my device is out of compliance'], ['User received an automated chat message about the endpoint compliance agent and does not know what to do.'], [('Explained the message; compliance agent checked in after restart.', ['compliance_scan_wait'])]),
 ]),
 'filevault': ('FileVault recovery & password sync', 9, ['Disk Encryption','Disk Encryption Reset'], 0.12, 0.5, [
   ('Generic FileVault recovery', 15, ['FileVault Recovery','Cannot get past FileVault login'], ['Customer is requesting assistance with a FileVault Recovery Key.'], [('Verified user identity, provided recovery key, user reset FileVault password.', ['filevault_recovery']), ('Resolved.', [])]),
   ('Linked to macOS update', 10, ['FileVault password needed for update','Cannot update - FileVault password'], ['The update asks for a password the user does not know.'], [('Provided recovery key; user set a new password and completed the update.', ['filevault_recovery','password_out_of_sync'])]),
   ('Linked to badge / smart card', 10, ['FileVault prompt after new badge'], ['After a badge change the Mac asks for the FileVault password.'], [('FileVault reset and smart card re-paired.', ['filevault_recovery','smartcard_pairing'])]),
   ('Password out of sync', 30, ['FileVault and keychain passwords differ'], ['FileVault, login and keychain passwords no longer match.'], [('Ran Self Service password sync, reset keychain.', ['self_service_fix','keychain_reset','password_out_of_sync'])]),
   ('Forgot password', 25, ['Forgot FileVault password'], ['User never types the local password and has forgotten it.'], [('Recovery key provided; password reset.', ['filevault_recovery'])]),
   ('New device / refresh', 20, ['FileVault recovery - new laptop'], ['New laptop setup, cannot unlock disk.'], [('Recovery key provided during setup.', ['filevault_recovery'])]),
 ]),
 'updates': ('macOS updates & compliance', 11, ['macOS Update','macOS Patch','Security Compliance','MDM Client'], 0.15, 0.65, [
   ('Password prompt blocks update', 10, ["Can't update Mac due to password prompt",'Update asking for password'], ['User is prompted for a password to install the security update and does not have it.'], [('Logged into local admin and reset user password; update completed.', ['local_admin_reset','password_out_of_sync']), ('Changed FileVault password, update installed.', ['filevault_recovery'])]),
   ('Update stalled or failed', 40, ['Update stuck at 50%','Unable to install macOS update'], ['Update downloads but never installs.'], [('Reinstalled macOS from recovery over the network.', ['reimage']), ('Cleared disk space and ran update.', [])]),
   ('Travel compliance check', 30, ['Non-compliant for international travel'], ['Pre-travel posture check failed.'], [('Waited for compliance agent rescan; device now compliant.', ['compliance_scan_wait']), ('Issued a travel loaner.', ['device_replaced'])]),
   ('Compliance notice', 30, ['Compliance agent notification'], ['User received a non-compliance notice.'], [('Compliance agent reinstalled.', ['compliance_scan_wait'])]),
   ('Version question', 40, ['Which macOS version is approved?'], ['User asks whether the newest macOS is approved.'], [('Advised the new major version is not approved yet.', [])]),
 ]),
 'privilege': ('Elevated privileges & software installs', 10, ['Admin Rights','Admin Rights Request','Software Installation'], 0.1, 0.55, [
   ('Request process help', 25, ['Service Request issue - elevated privileges','How do I request admin rights?'], ['Customer needs help submitting the request for temporary admin rights.'], [('Walked user through the request form.', [])]),
   ('Software install help', 45, ['Customer needs help installing software'], ['Needs a third-party app installed.'], [('Installed via Self Service.', ['self_service_fix'])]),
   ('Elevation not working', 30, ['Elevate button missing in Self Service','Admin rights approved but not working'], ['Approved request but the elevate option is missing.'], [('User was not signed in to Self Service; after sign-in the elevate button appeared.', ['privilege_group_fix']), ('Device was missing from the privilege group; added it.', ['privilege_group_fix'])]),
 ]),
 'network': ('Network access: Wi-Fi, NAC & VPN', 9, ['Wi-Fi','VPN Client','Network Connectivity'], 0.08, 0.7, [
   ('VPN client', 30, ['Cannot connect to VPN','VPN service unavailable'], ['VPN client says the service is unavailable.'], [('Restarted the VPN client service.', ['vpn_reinstall']), ('Reinstalled the VPN client from Self Service.', ['vpn_reinstall','self_service_fix'])]),
   ('Wi-Fi', 25, ['Wi-Fi keeps dropping','Cannot join corporate Wi-Fi'], ['Wi-Fi drops every few minutes.'], [('Reset the network access profile in Self Service.', ['network_profile_reset','self_service_fix'])]),
   ('NAC / wired', 25, ['Wired network refuses Mac'], ['Wired port refuses the device.'], [('Network access certificate expired; renewed profile.', ['network_profile_reset'])]),
 ]),
 'hardware': ('Hardware, peripherals & refresh', 10, ['Docking Station','Hardware Damage','Peripherals'], 0.1, 0.75, [
   ('Docks / monitors / peripherals', 100, ['Dock not detecting monitors','Keyboard not working'], ['External monitors not detected through the dock.'], [('Replaced the dock.', [])]),
   ('Damage / failure', 40, ['Cracked screen','Battery not charging'], ['Screen cracked.'], [('Breakfix device issued.', ['device_replaced'])]),
   ('Refresh / migration', 35, ['Help after laptop refresh'], ['Files missing after refresh.'], [('Restored data from backup.', [])]),
 ]),
 'account': ('Account lockout & password reset', 7, ['Account Unlock','Password Reset','Account Lockout'], 0.12, 0.4, [
   ('Directory account unlock', 100, ['Directory account unlock'], ['Customer is locked out of their directory account.'], [('Unlocked the account.', ['account_unlock']), ('Unlocked account and performed FileVault recovery.', ['account_unlock','filevault_recovery'])]),
   ('Suspended account', 100, ['Account suspended - training overdue'], ['Account suspended for overdue mandatory training.'], [('Account reinstated after training completion.', ['account_unlock'])]),
   ('Password reset', 100, ['Directory password reset'], ['Needs a directory password reset.'], [('Password reset.', [])]),
   ('Cannot log in, unspecified', 30, ['Unable to log in to Mac'], ['Cannot log in.'], [('Resolved.', [])]),
 ]),
 'admin': ('Ticket follow-up & admin', 4, ['Status Inquiry','Request Status Inquiry'], 0.0, 0.3, [
   ('Status inquiry', 25, ['Customer requests status of INC900000123','Ticket status update'], ['Customer asks for an update on an existing ticket.'], [('Provided status update.', [])]),
 ]),
 'keychain': ('Keychain, SSO & certificates', 6, ['Certificates','Keychain'], 0.35, 0.6, [
   ('Keychain password prompts', 35, ['Keychain password prompt keeps appearing','Login keychain prompt after update'], ['Keychain asks for a password every few minutes.'], [('Renamed the Keychains folder to Keychains_old and logged back in.', ['keychain_reset'])]),
   ('Kerberos / SSO', 20, ['Kerberos ticket not renewing','Platform SSO registration failed'], ['SSO extension shows an error.'], [('Ran SSO reset in Self Service.', ['self_service_fix'])]),
   ('Certificate errors', 15, ['Browser certificate error'], ['Browser rejects the certificate.'], [('Re-imported certificates.', [])]),
 ]),
 'apps': ('Other applications', 8, ['PDF Editor','Web Browser','File Transfer'], 0.15, 0.65, [
   ('Apps', 15, ['PDF editor will not open','Browser crashing'], ['Application fails to open.'], [('Reinstalled the app.', [])]),
 ]),
 'printing': ('Printing (Mac side)', 4, ['Printer Connectivity','Print Release'], 0.05, 0.7, [
   ('Printing', 20, ['Cannot add printer','Print jobs stuck'], ['Printer queue not working.'], [('Re-added the print queue.', [])]),
 ]),
 'backup': ('Backup', 3, ['Backup Agent'], 0.1, 0.6, [
   ('Backup', 15, ['Backup agent not running','Restore files from backup'], ['Backup has not run for 10 days.'], [('Reinstalled backup agent.', [])]),
 ]),
}
MOBILE = ('iOS / iPadOS / Android mobile (out of scope)', ['Mobile MDM','Mobile Enrollment','Mobile Compliance'])
WINDOWS = ('Windows / PC (out of scope)', ['Windows Update','Windows OS'])

def business_days(start, n):
    d = dt.date.fromisoformat(start); out = []
    while len(out) < n:
        if d.weekday() < 5: out.append(d)
        d += dt.timedelta(days=1)
    return out

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--rows', type=int, default=6000); ap.add_argument('--seed', type=int, default=7); ap.add_argument('--out', default='.')
    a = ap.parse_args(); rng = random.Random(a.seed)
    os.makedirs(a.out, exist_ok=True)
    days = [dt.date(2031,1,6) + dt.timedelta(days=i) for i in range(360)]
    day_w = [1.0 if d.weekday() < 5 else 0.05 for d in days]
    mac_assets = [f'MAC-{i:06d}' for i in range(1, 2601)]; mac_w = [1/(i**0.55) for i in range(1, 2601)]
    models = [('Standard Laptop (macOS)', 70), ('Lightweight Laptop (macOS)', 22), ('Engineering Workstation (macOS)', 3), ('Loaner Laptop (macOS)', 5)]
    asset_model = {aid: rng.choices([m for m,_ in models],[w for _,w in models])[0] for aid in mac_assets}
    asset_site = {aid: rng.choices(SITES, SITE_W)[0] for aid in mac_assets}
    keys = list(T); kw = [T[k][1] for k in keys]
    rows, truth = [], []
    def make(theme_key=None, day=None, platform='macOS', sub_name=None):
        n = len(rows) + 1
        day = day or rng.choices(days, day_w)[0]
        created = dt.datetime.combine(day, dt.time(rng.randint(7,17), rng.randint(0,59), rng.randint(0,59)))
        device = 'Mac'
        if platform == 'macOS':
            aid = rng.choices(mac_assets, mac_w)[0]; asset = f'{aid} - {asset_model[aid]}'; site = asset_site[aid]
            name, w, cats, gshare, esc, subs = T[theme_key]
            if sub_name: sub = next(s for s in subs if s[0] == sub_name)
            else: sub = rng.choices(subs, [s[1] for s in subs])[0]
            cat3 = rng.choice(GENERIC) if rng.random() < gshare else rng.choice(cats)
            short = rng.choice(sub[2]); desc = rng.choice(sub[3]); close, tags = rng.choice(sub[4]); theme = name; subtheme = sub[0]
        elif platform == 'mobile':
            device = rng.choices(['iPad','iPhone','Android'], [60,30,10])[0]
            aid = f'IPD-{rng.randint(1,400):06d}' if device == 'iPad' else rng.choice(mac_assets)
            asset = f'{aid} - Tablet (iPadOS)' if device == 'iPad' else f'{aid} - {asset_model[aid]}'; site = rng.choices(SITES, SITE_W)[0]
            cat3 = rng.choice(MOBILE[1]); short = rng.choice(['Mobile MDM support - cannot access email','Company app enrollment fails'])
            desc = f'Type of Device (iPad | iPhone | Android): {device}\nCurrent OS: {rng.randint(14,18)}.{rng.randint(0,4)}'
            close, tags = 'Re-enrolled device in mobile MDM.', []; theme, subtheme, esc = MOBILE[0], device, 0.5
        else:
            aid = f'PC-{rng.randint(1,300):06d}'; asset = f'{aid} - Standard Laptop (Windows)'; site = rng.choices(SITES, SITE_W)[0]
            cat3 = rng.choice(WINDOWS[1]); short, desc = 'Windows update failing', 'Windows update error.'; close, tags = 'Ran Windows update repair.', []; theme, subtheme, esc = WINDOWS[0], 'Windows', 0.6
        if rng.random() < 0.08 and platform == 'macOS':  # thin close notes, tags not recoverable
            close, tags = rng.choice(['Resolved.','Resolving ticket.','Closed.']), []
        if rng.random() < 0.06:  # fictional contact details, for testing export scrubbing
            desc += f'\nCallback: (555) 01{rng.randint(0,9)}-{rng.randint(1000,9999)}  Email: user{rng.randint(1,999):03d}@example.com'
        if rng.random() < 0.025 and platform == 'macOS':
            close, tags = 'We were unable to contact you, so we are resolving your incident.', ['no_response']
        tech = rng.choice(TECHS); ts = created + dt.timedelta(minutes=rng.randint(5, 600))
        stamp = lambda t, kind: f"{t.strftime('%m-%d-%Y %H:%M:%S')} - {tech} ({kind})"
        notes = [stamp(ts, 'Work notes'), *TEMPLATE_BLOCK]
        kb = {'filevault':'Mac Support: Recovering a Forgotten FileVault Password','smartcard':'Smart Card Support: Requesting or Removing an Exemption','privilege':'Requesting and Using Temporary Admin Rights'}.get(theme_key)
        if kb: notes += [f'Knowledge article KB9{rng.randint(100000,100003)}:', kb]
        notes += [stamp(ts + dt.timedelta(minutes=3), 'Work notes'), close]
        escalated = rng.random() < esc
        group = rng.choice(['Field Support - ' + site]) if escalated else 'Service Desk'
        rows.append({'Asset': asset, 'Number': f'INC9{n:08d}', 'Created': created.strftime('%Y-%m-%d %H:%M:%S'), 'Location': site,
            'Short description': short, 'Description': desc, 'State': rng.choices(['Closed','Resolved','Canceled'],[97,2.5,0.5])[0], 'State reason': None,
            'Additional comments': f"{stamp(ts + dt.timedelta(minutes=4),'Additional comments')}\n{close}", 'Work notes': '\n'.join(notes),
            'Category': 'End User Services', 'Category 3': cat3, 'Assignment Group': group, 'Close notes': close,
            'Time to first escalation': str(rng.randint(60, 9000)) if escalated else '', 'Reassignment count': str(rng.randint(1,3) if escalated else 0), 'Reopen count': str(1 if rng.random() < 0.014 else 0)})
        truth.append({'Number': rows[-1]['Number'], 'true_platform': platform, 'true_device': device, 'true_theme': theme, 'true_subtheme': subtheme, 'true_tags': ';'.join(sorted(set(tags)))})
    # planted release surges first, so they are reproducible
    surge_rows = {}; scale = a.rows / 6000   # surges grow with --rows so they stay visible above the baseline
    releases = [(n, s, b, {k: max(1, round(v * scale)) for k, v in e.items()}) for n, s, b, e in RELEASES]
    for rname, start, nbd, extra in releases:
        cnt = 0
        for d in business_days(start, nbd):
            for tk, per_day in extra.items():
                for _ in range(per_day):
                    sub = {'filevault':'Linked to macOS update','updates':'Password prompt blocks update','keychain':'Keychain password prompts','account':'Directory account unlock'}[tk]
                    make(tk, d, sub_name=sub); cnt += 1
        surge_rows[rname] = cnt
    base_n = a.rows - len(rows)
    for _ in range(base_n):
        r = rng.random()
        if r < 0.03: make(platform='mobile')
        elif r < 0.04: make(platform='windows')
        else: make(rng.choices(keys, kw)[0])
    df = pd.DataFrame(rows, columns=COLUMNS).sort_values('Created', ascending=False)
    gt = pd.DataFrame(truth).set_index('Number').loc[df['Number']].reset_index()
    df.to_excel(f'{a.out}/synthetic_export.xlsx', sheet_name='Page 1', index=False)
    gt.to_csv(f'{a.out}/ground_truth.csv', index=False)
    mac = gt[gt.true_platform == 'macOS']
    exp = {'seed': a.seed, 'rows': len(df), 'date_min': df.Created.min(), 'date_max': df.Created.max(),
           'by_platform': dict(Counter(gt.true_platform)), 'android_tickets': int((gt.true_device == 'Android').sum()),
           'mac_by_theme': dict(Counter(mac.true_theme).most_common()),
           'planted_releases': [{'name': n, 'start': s, 'business_days': b, 'extra_tickets_per_business_day': e, 'extra_tickets_total': surge_rows[n]} for n,s,b,e in releases],
           'tag_counts': dict(Counter(t for ts in mac.true_tags if ts for t in ts.split(';')).most_common())}
    json.dump(exp, open(f'{a.out}/expected_results.json','w'), indent=2)
    print(json.dumps({k: exp[k] for k in ('rows','by_platform','android_tickets')}))

if __name__ == '__main__':
    main()
