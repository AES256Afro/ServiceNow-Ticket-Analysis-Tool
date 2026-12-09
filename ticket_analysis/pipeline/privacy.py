"""PII detection and scrubbing. Every CSV, workbook and HTML export passes through here."""
from __future__ import annotations

import re
from collections import Counter

import pandas as pd

PII_PATTERNS = {
    'email': re.compile(r'[\w.+-]+@[\w-]+\.[\w.-]+'),
    'phone': re.compile(r'\(?\b\d{3}\)?[ .-]?\d{3}[ .-]\d{4}\b'),
    'ticket_number': re.compile(r'\b(?:INC|RITM|REQ|PRB|CHG)\d{7,}\b'),
}
# PII_PATTERNS are the spec's three detectors; the acceptance report counts rows with them, so they
# stay fixed. Scrubbing uses the wider set below, which also catches what real exports carry:
# international and unseparated numbers, URL-encoded or apostrophe addresses, lower-case or
# spaced ticket numbers and more record prefixes, and the network, device and account identifiers
# below. It over-redacts some plain numbers on purpose (a four-part version reads as an IP).
# Order matters: a URL query or path is cut before the email and phone patterns see its parts. The
# (?!\[...\]) guards let check_snapshot rescan scrubbed text without matching a placeholder.
# IPv4-mapped IPv6 goes first (::ffff:192.0.2.1), or the IPv6 branch would stop at the first octet.
_IPV4_MAPPED = r'(?<![\w:])(?=[0-9a-f:]*::)[0-9a-f:]*:(?:\d{1,3}\.){3}\d{1,3}(?!\w|\.\d)'
_IPV4 = r'(?<![\w.])(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?!\w|\.\d)'
# IPv6 needs "::" or eight groups, so a clock time (10:30:45) never matches; it needs a digit and cannot end
# on ":", so "Status :: Closed", "cafe::" and "12:00::" stay text.
_IPV6 = (r'(?<![\w:])(?=[0-9a-f:]*::|(?:[0-9a-f]{1,4}:){7})(?=[0-9a-f:]*\d)'
         r'[0-9a-f]{0,4}(?::[0-9a-f]{0,4}){2,7}(?<!:)(?![\w:])')
# A serial listed after the first: upper-case letters and digits mixed, not an error code (0x...) or KB number.
_LISTED_CODE = r'(?!0x|KB\d)(?-i:(?=[A-Z]*\d)(?=\d*[A-Z])[A-Z0-9]{{{},{}}})'
_LIST_MARK = r'[ \t]*+(?:[-*•]|\d{1,2}[.)])?[ \t]*+'
# Folders under a home root that belong to no one.
_SHARED_FOLDERS = r'Shared|Public|Default|All Users|Guest'
# Words after a credential label that describe the ticket's state rather than give the value.
_STATUS_WORDS = (r'reset|resetting|expired|expires|changed|mismatch|incorrect|wrong|updated|rotated|required|sent|'
                    r'provided|same|unknown|none|done|n/?a|not|locked|synced|accepted|rejected|pending|emailed|set|ok|'
                    r'tbd|unchanged|temporary|verbal|given|via|in|complexity|out')
# Symbols that make a value look like a credential rather than a word.
_SYMBOLS = r'!@#$%^&*?_+=~'
# Values after a credential label that are the ticket's diagnostic content: a status word (whole, before a space or
# the end, so "Reset!2026" is still a password), a Win32 or HRESULT code, a count with its unit (also "90days",
# "12characters"), a path (pwd: /var/log is the shell's working directory), an ISO date, a version (macOS14.2,
# 802.1x), an OS name with its number (Windows11) and a Wi-Fi security mode (WPA, WPA2-Enterprise). A version or
# OS name followed by a credential symbol ("Windows11!", "macOS14.2+") is still a password.
_NOT_SECRET = (rf'(?:{_STATUS_WORDS})(?=[.,;:!)]?(?:[\s"\'<]|$))|0x[0-9a-f]{{4,8}}\b'
               r'|\d{1,3}[ \t-]?(?:days?|chars?|characters?|attempts?|tries|minutes?|hours?|left)\b'
               r'|[/~]|[A-Za-z]:\\|\d{4}-\d{2}-\d{2}\b'
               rf'|[a-z]*\d+(?:\.\d+)+[a-z]?(?![\w{_SYMBOLS}]|\.\d)'
               rf'|(?:windows|win|macos|ios|ipados|office)[ ]?\d{{1,2}}(?:\.\d+)*(?![\w{_SYMBOLS}]|\.\d)'
               r'|wpa[23]?(?:-(?:enterprise|personal|psk))?\b')
# Folder names that a lower-case path can hold before a user-like name (appdata\\local, etc\\hosts); they are not
# Windows domains.
_FOLDER_WORDS = (r'appdata|local|locallow|roaming|temp|tmp|windows|winnt|system32|syswow64|drivers|etc|users|documents|'
                 r'desktop|downloads|library|programdata|microsoft|apple|google|bin|sbin|lib|src|logs?|cache|caches|'
                 r'config|data|home|public|shared|default|share|dept|inetpub|wwwroot|packages|scripts|modules|output|'
                 r'build|dist|policies|profiles?|preferences|support|var|usr|opt|private|volumes|applications')
# Endings that make a dotted name a domain (corp.example.com\user), not a package or provider name.
_DOMAIN_SUFFIX = r'com|net|org|local|lan|corp|internal|intra|ad|edu|gov|mil|int|io|[a-z]{2}'
# A value that looks like a credential: it holds a digit or a symbol, or is long. "token: expired" does not.
_CREDENTIAL = rf'(?=[^\s,;"\'<>]*[\d{_SYMBOLS}]|[^\s,;"\'<>]{{16}})'
# Where a separator is loose (a space, "is", a dash), short values are prose: "forgot password 3 times", "token is
# 401", "Password 2FA". Passwords under six characters are rare enough to let those through.
_LONG_VALUE = r'(?=[^\s,;"\'<>]{6})'
# A label may be glued to a prefix by "_", "-" or a camelCase step (DB_PASSWORD, --password, newPassword).
_LABEL_START = r'(?<![\w-])(?:[\w-]*?(?:[_-]|(?-i:(?<=[a-z])(?=[A-Z]))))?'
_PASSWORD_NAMES = r'pass(?:word|wd|code|phrase)|pwd'
_SECRET_NAMES = (r'client[_ -]?secret|secret(?:[_ -]?(?:access[_ -]?)?key)?|(?:x-)?api[_ -]?key'
                 r'|(?:(?:access|refresh|id|auth)[_ -]?)?token|(?:wi-?fi|wpa2?|network)[ -]key|recovery[ -]key'
                 r'|psk|pre-?shared[ -]key')
# Parameters that hold a secret in a URL. The generic names (code, key, session) count only here, since
# "exited with code=127" or "plist key=CFBundleVersion" in prose is the ticket's diagnostic content.
_URL_SECRET_NAMES = (rf'{_PASSWORD_NAMES}|(?:access_|refresh_|id_|client_)?(?:token|secret)|(?:x-)?api[_-]?key'
                     r'|code|key|sig|signature|sas|session|sid|jsessionid')
# Between a label and its value: ":" or "=" and the code forms "=>", ":=", "::" (with the value allowed on one of
# the next three lines, as mail lays it out, when it looks like a credential), or ">" (XML), "->", "is", a dash, a
# table cell border or plain space, where the value must look like a credential and be _LONG_VALUE. A loose value
# never starts with a separator character, so a second pass leaves the "=" of "password = [SECRET]" alone, nor
# with "(", so "Password (temp):" goes to _QUALIFIER; and it is never a key=value pair, so "token expiry=3600"
# keeps its setting. An opening quote belongs to the label, so the closing one stays balanced.
_DASH = r'-|–|—'
# Atomic: given "password := x" on a second pass, a plain group backtracks from ":=" to ":" and takes "=" as the
# value, giving "password :[SECRET] [SECRET]".
# A line break may be a lone CR (old Mac text) or CR CR LF (wmic output).
_COLON = rf'[ \t]*(?>=>|:=|::|[:=])(?:(?:[ \t]*(?:\r*\n|\r)){{1,3}}+(?=[ \t]*+["\']?{_CREDENTIAL}))?[ \t]*+["\']?'
_LOOSE = (rf'(?:[ \t]*(?:->|>|\bis\b(?:[ \t]+now\b)?:?|{_DASH}|\||</t[dh]>[ \t]*<t[dh][^<>]*>)[ \t]*|[ \t]+)["\']?'
          rf'(?=[^\s,;"\'<>=:|(-])(?![\w.-]+=[^\s=]){_CREDENTIAL}{_LONG_VALUE}')
# Between a password or secret label and its separator: "(temp)", "(LAPS)", "for MAC-001", "for the guest
# network". After one only a _COLON form (":", "=", "=>", ":=", "::"), "is" or a dash separates, so "password for
# user jdoe123 locked" keeps the account name for its own pattern, and the value must look like a credential, so
# "Password for Wi-Fi: see poster" stays.
_QUALIFIER = r'(?:[ \t]*\([^()\n]{1,30}\)|[ \t]+for[ \t]+[^:\n.]{1,40}?)'
# A value after a space: it must look like a credential and be _LONG_VALUE.
_SPACED_VALUE = rf'[ \t]+["\']?{_CREDENTIAL}{_LONG_VALUE}'
# Verbs that give a password or key a new value ("set to", "reset to", "changed to").
_SET_VERBS = r'set|reset|change|changed|update|updated'
# "=" takes any value but a status word or other diagnostic content (_NOT_SECRET): in key=value text the label is
# a setting name, not prose.
_EQUALS = r'[ \t]*=[ \t]*+["\']?'


def _worded_forms(names: str) -> str:
    """The forms of a label in prose, for the password and secret_label patterns alike."""
    # "Password (LAPS): x", "API key for prod is x": a qualifier, then a separator.
    return (rf'|(?:{names}){_QUALIFIER}(?:{_COLON}{_CREDENTIAL}|[ \t]+(?:is|{_DASH}){_SPACED_VALUE})'
            # "password was reset to X", "token was X": the gap stops at a full stop, so it stays in one sentence.
            rf'|(?:{names})\b[^.\n]{{0,30}}?\b(?:(?:{_SET_VERBS})[ \t]+to:?|was){_SPACED_VALUE}'
            # "set temp password to X", "changed the client secret for prod to X": up to three words between the
            # verb and the label.
            rf'|\b(?:{_SET_VERBS})[ \t]+(?:[\w\'’-]+[ \t]+){{0,3}}?(?:{names})(?:[ \t]+for[ \t]+[^\s.]+)?[ \t]+to:?'
            rf'{_SPACED_VALUE}')


# A capitalised name word (Jane, O'Brien, McDonald, Ann-Marie, J.), and up to four of them. The first may not be a
# word that addresses a group or desk ("Hi team,", "Thanks, IT Support"), and the run stops at the end of the line.
_NAME_WORD = r"(?-i:[A-Z](?:['’][A-Z])?[a-z]*(?:[A-Z][a-z]+)?(?:['’-][A-Z]?[a-z]+)*(?<=[a-z])(?![A-Za-z])|[A-Z]\.)"
_NOT_NAMES = (r'team|all|everyone|everybody|there|folks|guys|both|sir|madam|colleagues?|support|service|helpdesk|help|'
              r'desk|it|user|users|customer|unknown|none|n/a|same|see|the|admin|technician|tech|apple|mac|for|again|'
              r'regards|resolved|closed|fixed|done|completed|pending|update|updated|note|notes|status|issue|ticket|'
              r'please|in|advance|so|very|much|and|you|a|an')
_NAME = rf'(?!(?i:{_NOT_NAMES})\b){_NAME_WORD}(?:[ \t]+{_NAME_WORD}){{0,3}}+(?![\w\[])'
# A sign-off's next line that is ticket text, not a signature.
_NOT_NAME_LINE = r'(?i:(?:' + _NOT_NAMES + r')\b)'


SCRUB_PATTERNS = {
    # User name and password in a URL (https://jsmith:pw@intranet/, smb://CORP;jsmith:pw@fs01/). It runs first:
    # a dotless host is never an email, and the email pattern would keep the user name. As in a browser, the
    # log-in runs to the last "@" before the host, so a password with an "@" goes too. The prefix is the whole
    # run of scheme characters ("1.https://"), read once, so a long word stays linear.
    'url_userinfo': re.compile(r'((?<![a-z0-9+.-])[a-z0-9+.-]*+://)(?!\[URL_USER\]@)'
                               r'(?:(?:[^\s/@<>"\'?#]|\'(?=\w))*+@)++',
                               re.IGNORECASE),
    # The same with no scheme, as mount_smbfs and mount -t smbfs take it (//jdoe:pw@fs01/share).
    'mount_userinfo': re.compile(r'((?<![\w:/])//)(?!\[URL_USER\]@)(?:[^\s/@<>"\']|\'(?=\w))*+@'),
    # A query string or fragment can carry a reset or OAuth token (#access_token=); the host and path stay,
    # they name the service. The path stops before another "://", so a cell of pasted URLs is scanned once,
    # not once per URL. The delimiter is kept, so a fragment still reads as a fragment.
    'url_query': re.compile(
        # An apostrophe inside a word (Bob's-guide) is part of the URL; one before a space or the end closes
        # a quote.
        r'(\bhttps?://(?:[^\s?#<>"\':]|:(?!//)|\'(?=\w))++)([?#])'
        r'(?!\[URL_QUERY\]'
        # a KB article number followed only by closing punctuation or the end of the URL
        r'|(?<=\?)sysparm_article=KB\d+(?=[\s"\'<>]|[).,;:!?]+(?:[\s"\'<>]|$)|$)'
        # a plain page anchor or app route (#Troubleshooting, #/route/view): no "=" or "&", so no token
        r'|(?<=#)[^\s<>"\'=&?]{0,64}(?=[\s<>"\']|$))'
        r'(?:[^\s<>"\']|\'(?=\w))+', re.IGNORECASE),
    # A secret parameter in a URL, also one typed without its scheme (www.example.com/reset?token=...). The
    # delimiter is part of the match, so an evidence snippet never starts inside it and shows the value.
    'secret_param': re.compile(rf'([?&#;](?:{_URL_SECRET_NAMES})=)(?!\[SECRET\])[^&;\s#"\'<>]+', re.IGNORECASE),
    # BitLocker (8 groups of 6 digits, joined by dashes or spaces) and FileVault (6 groups of 4) recovery keys
    # unlock a disk; the shapes are specific enough without a label. It runs before the labels, so "Recovery key"
    # does not take the first group alone.
    'recovery_key': re.compile(r'(?<![\w-])\d{6}([ -])\d{6}(?:\1\d{6}){6}(?![\w-])'
                               r'|(?<![\w-])[A-Z0-9]{4}(?:-[A-Z0-9]{4}){5}(?![\w-])'),
    # Password labels anywhere: "Password: x", DB_PASSWORD=x, "password": "x", <password>x<, -Password x,
    # "password is x". After ":" or "=" any value counts but diagnostic content; otherwise it must look like one.
    # Bare "pass" and "pw" are words too ("pass the ticket to L2", "pass=12 fail=1"), so after ":" or "=" their
    # value must look like a credential and be _LONG_VALUE, and they take no loose separator.
    'password': re.compile(rf'({_LABEL_START}(?:(?:{_PASSWORD_NAMES})["\']?(?:{_COLON}|{_LOOSE})'
                           rf'|(?:pass|pw)["\']?{_COLON}{_CREDENTIAL}{_LONG_VALUE}'
                           + _worded_forms(_PASSWORD_NAMES) + '))'
                           rf'(?!\[SECRET\]|{_NOT_SECRET})[^\s,;"\'<>]+', re.IGNORECASE),
    # A password in an XML element's value attribute (<password value="x"/>, <passwd value='x'>).
    'password_attr': re.compile(rf'(<[\w:-]*(?:{_PASSWORD_NAMES})[\w:-]*[ \t][^<>]{{0,80}}?\bvalue=["\'])'
                                r'(?!\[SECRET\])[^"\'<>]+', re.IGNORECASE),
    # Other secret labels (secret, API key, tokens, Wi-Fi and recovery keys): "=" takes any value but a status
    # word or other diagnostic content, other separators only one that looks like a credential, so "token: expired"
    # stays.
    # A session ID label is also a Windows session number (SessionId=3), so its value must look like a token.
    'secret_label': re.compile(rf'({_LABEL_START}(?:(?:{_SECRET_NAMES})["\']?'
                               rf'(?:{_EQUALS}|{_COLON}{_CREDENTIAL}|{_LOOSE})'
                               + _worded_forms(_SECRET_NAMES) +
                               rf'|session[_ -]?id["\']?(?:{_COLON}{_CREDENTIAL}{_LONG_VALUE}|{_LOOSE})))'
                               rf'(?!\[SECRET\]|{_NOT_SECRET})[^\s,;"\'<>]+', re.IGNORECASE),
    # An Authorization header's value under any scheme (Bearer, Basic, NTLM, Negotiate, Digest); elsewhere a
    # bearer value must look like a token, so "Bearer token expired" keeps its words.
    'bearer': re.compile(r'(\bAuthorization:[ \t]*+[A-Za-z][\w-]*[ \t]++'
                         r'|\bBearer[ \t]++(?=[\w.~+/-]{16}|[\w.~+/-]*\d))'
                         r'(?!\[SECRET\])[\w.~+/=-]+', re.IGNORECASE),
    # A cookie header carries session IDs; the whole value goes. It starts with name=value, so "browser cookie:
    # cleared" is prose.
    'cookie': re.compile(r'(\b(?:Set-)?Cookie:[ \t]*+)(?!\[SECRET\])(?=[\w.$-]+=)[^\r\n]+', re.IGNORECASE),
    # runas /user:jsmith, net use ... /user:CORP\jsmith: whatever the case of the domain. /user:current is a flag
    # value, not an account.
    'user_switch': re.compile(r'((?<![\w/])/user:)(?!\[ACCOUNT\]|current\b)[^\s"\'<>]+', re.IGNORECASE),
    'jwt': re.compile(r'\beyJ[\w-]{8,}\.[\w-]{8,}\.[\w-]+'),
    # An AWS access key ID names the key pair; it needs no label.
    'aws_key': re.compile(r'\b(?:AKIA|ASIA)[0-9A-Z]{16}\b'),
    # curl -u user:password, -uuser:password, --user user:password: the password after the first colon, when it looks
    # like one ("uname -u x:y" is not a login).
    'cli_user': re.compile(rf'((?<!\S)(?:-u[ \t]*|--user[ \t]+)[^\s:-][^\s:]*:)(?!\[SECRET\]){_CREDENTIAL}'
                           r'[^\s,;"\'<>]+'),
    # Commands that take a password as a plain argument: ConvertTo-SecureString 'x', net user name x,
    # net use drive \\server\share x [/user:name] or /user:name x, dscl . -passwd /Users/name [old] new,
    # security add-generic-password ... -w x, sshpass -p x. Outside quotes the value must
    # look like a credential, so "net user jsmith to check last logon" stays.
    'cli_password': re.compile(r'(\bConvertTo-SecureString[ \t]+(?:-String[ \t]+)?["\']'
                               rf'|(?:\bnet[ \t]+user[ \t]+(?:"[^"\n]{{1,40}}"|[^\s/"\']+)'
                               r'|\bnet[ \t]+use\b(?:[^\n]{0,40}?\\\\\S+|[^\n]{0,120}?/user:\S+)'
                               rf'|\bsshpass[ \t]+-p)[ \t]+(?:["\'](?!\$)|(?![/*$-]){_CREDENTIAL})'
                               r'|\bdscl\b[^\n]{0,80}?[ \t]-passwd[ \t]+\S+[ \t]+'
                               r'(?:(?!\[SECRET\])[^\s/*]\S*[ \t]+(?=[^\s/-]))?'
                               r'|\bsecurity[ \t]+(?:add|set)-\w+-password\b[^\n]{0,200}?[ \t]-w[ \t]+)'
                               r'(?!\[SECRET\]|[/*-])[^\s"\'<>]+', re.IGNORECASE),
    # The folder after a home or profile root is the account name; the shared system folders are not.
    # A web page path (https://intranet/home/dashboard) is not a home folder; scrub() checks for that.
    'user_path': re.compile(r'(/Users/|/home/|\b[A-Z]:\\\\?(?:Users|Documents and Settings)\\\\?'
                           r'|\\\\[\w.$-]+\\(?:home|users)\$?\\)'
                           rf'(?!\[USER_PATH\]|(?:{_SHARED_FOLDERS})(?:[/\\\s"\'<>]|$))'
                           r'(?:[^\s/\\<>"\']|\'(?=\w))+', re.IGNORECASE),
    # The same in a URL-encoded path (%2FUsers%2Fjsmith).
    'user_path_encoded': re.compile(rf'(%2F(?:Users|home)%2F)(?!\[USER_PATH\]|(?:{_SHARED_FOLDERS})(?![\w.$-]))'
                                    r'[\w.$-]+', re.IGNORECASE),
    # Upper-case NETBIOS-style domain (jsmith@CORP): no dot, so the email pattern does not see it. And the
    # Windows sign-in form, DOMAIN\user or corp.example.com\user. The domain is upper case or dotted, so a path
    # ("Program Files\Microsoft", C:\Users\) stays; registry hives and built-in principals are not accounts.
    'account': re.compile(
        r'(?<![\w.+-])[\w.+-]+@[A-Z][A-Z0-9-]{1,14}\b(?!\.\w)'
        r'|(?<![\w\\.$-])(?!(?:HKLM|HKCU|HKCR|HKU|HKCC|AUTHORITY|BUILTIN|NT|SOFTWARE|SYSTEM|SECURITY|HARDWARE|SAM|'
        r'SERVICE|APPPOOL|WORKGROUP)\\)'
        # A dotted domain ends in a domain suffix, so a package or provider name (com.microsoft.teams\Cache,
        # Microsoft.PowerShell.Core\FileSystem) is not read as one.
        rf'(?:[A-Z][A-Z0-9-]{{1,14}}|(?i:[a-z][\w-]*(?:\.[\w-]+)*\.(?:{_DOMAIN_SUFFIX})))'
        r'\\(?!\[)[\w.$-]*[A-Za-z][\w.$-]*'
        # Domains in any case (contoso\jsmith, Contoso\jsmith), a registry hive's name used as a domain (SAM\jsmith)
        # and dotted internal domains with no public suffix (corp.contoso\jsmith). A folder name in any case could be
        # read the same way, so here the account must start in lower case and end the path ("Windows\System32",
        # "appdata\local\temp" and "SOFTWARE\Microsoft" stay), and common folder names, built-in principals and
        # reverse-DNS bundle names (com.apple.x\cache) are not domains.
        r'|(?<![\w\\.$/:-])(?!(?i:HKLM|HKCU|HKCR|HKU|HKCC|AUTHORITY|BUILTIN|NT|SERVICE|APPPOOL|WORKGROUP'
        rf'|{_FOLDER_WORDS})\\)(?!(?i:com|org|net|io|edu|gov|co|de|uk|fr|us)\.)'
        r'(?i:[a-z][\w-]{1,14}(?:\.[a-z][\w-]*)*)\\(?=[a-z])[\w.$-]*[A-Za-z][\w.$-]*(?![\w.$-]*\\)'),
    # Colon form also without leading zeros, as macOS arp prints it (a4:83:e7:1:2:3).
    # Cisco writes it dotted (a483.e79a.bc03).
    'mac_address': re.compile(r'(?<![\w:.-])(?:[0-9a-f]{2}(?:-[0-9a-f]{2}){5}|[0-9a-f]{1,2}(?::[0-9a-f]{1,2}){5}'
                              r'|[0-9a-f]{4}\.[0-9a-f]{4}\.[0-9a-f]{4})(?![\w:-]|\.\w)', re.IGNORECASE),
    # Twelve hex digits with no separators count only after a MAC label, which stays.
    'mac_labelled': re.compile(r'(\bMAC(?:[ \t]+address)?[ \t]*+[:#]?[ \t]*+)[0-9A-F]{12}\b', re.IGNORECASE),
    'ip': re.compile('|'.join((_IPV4_MAPPED, _IPV4, _IPV6)), re.IGNORECASE),
    # A serial column in a table: PowerShell Format-Table output (a header line, then a rule of dash runs, one per
    # column), a markdown pipe table and HTML rows. The match is the header and the rows under it; _serial_table
    # replaces the cells of the column whose header names a serial and leaves every other column as it was.
    'serial_table': re.compile(
        # Each form's header must name a serial, so the pattern matches only tables it may change.
        r'^(?=[^\n]*?(?:serial|s/?n\b))[^\n]*+\r*\n[ \t]*+-{3,}(?:[ \t]++-{3,})++[ \t]*+(?:\r*\n[^\n]*\S[^\n]*+)++'
        r'|^(?=[^\n]*?(?:serial|s/?n\b))[ \t]*+\|?[^\n|]*+(?:\|[^\n|]*+)++\r*\n[ \t]*+\|?[ \t]*+:?-{3,}:?[ \t]*+(?:\|[ \t]*+:?-{3,}:?[ \t]*+)++\|?'
        r'[ \t]*+(?:\r*\n[ \t]*+\|?[^\n|]*+(?:\|[^\n|]*+)++)++'
        r'|<tr\b(?=(?:(?!</tr>)[\s\S]){0,2200}?(?:serial|s/?n\b))[^<>]{0,200}>(?:(?!</?tr\b)[^<]|<(?!/?tr\b)){0,2000}+</tr>'
        r'(?:\s*+<tr\b[^<>]{0,200}>(?:(?!</?tr\b)[^<]|<(?!/?tr\b)){0,2000}+</tr>)++',
        re.IGNORECASE | re.MULTILINE),
    # Only a labelled serial: a bare 12-character code is as likely a model or error code. Up to 40 characters
    # may sit between label and value ("Serial Number (system): ", "serial number of the device is "). The gap
    # may not cross a clause or a new sentence ("; ", ", ", ". Error"), so a code there is kept; punctuation
    # right before the value ("Serial number, C02...", "S/N. C02...") is part of the label.
    # Group 1 is the label and gap, group 2 the codes; _serial replaces each code and keeps the separators.
    'serial': re.compile(
        r'(\b(?-i:(?!SERIAL\]))(?:serials?(?:\s*(?:numbers?|nos?\.?|#))?|s/n'
        # "SN" alone is a label before a colon, or right before a code ("SN C02ZQ5SER5")
        r'|sn(?=\s*[:#]|[ \t]+(?=[A-Z]*\d)[A-Z0-9]{8,14}\b))'
        # Whitespace runs are possessive (*+): a label before a long run of spaces would otherwise try every split
        # of the run between them, quadratic in its length.
        r'[ \t]*+(?:'
        # The value on the next line, optionally as a list item ("Serial numbers:\n- C02..."). It counts when it
        # is an upper-case code with three or more digits, or a code of any case that fills its line or starts a
        # list there; "Serial number\nOffice365 reinstalled" and "Windows11 update pending" are sentences.
        # Between label and value: a short qualifier ("Serial Number (system):"), a colon, a closing table cell,
        # up to three line breaks (blank lines from mail converted to text; \r\r\n from captured wmic output), a
        # dashed header rule (PowerShell table output: "SerialNumber\n------------\n5CD1234XYZ") and an opening
        # table cell. Multi-column tables (Format-Table, markdown, HTML rows) are read by serial_table.
        r'(?:\([^)\n]{1,30}\)[ \t]*+)?(?::[ \t]*+)?(?:</t[dh]>[ \t]*+)?(?:\r*\n[ \t]*+){1,3}+'
        r'(?:-{3,}[ \t]*+\r*\n)?(?:<t[dh][^>\n]{0,40}>)?'
        rf'{_LIST_MARK}'
        r'(?=(?-i:(?=(?:[A-Z]*\d){3})[A-Z0-9]{8,14})\b|[A-Z0-9]{8,14}(?:[ \t]*(?:[\r\n]|$)|\s*[,/]|\s+(?:and|&)\s))'
        # or later on the same line; the gap never crosses a line break or a placeholder, so a second scrub finds
        # nothing new
        r'|(?:(?![;,]\s|\.\s+(?-i:[A-Z][a-z]|[A-Z]{2,}\b)|\[SERIAL\])[^\n]){0,40}?(?:[.;,:][ \t]*+)?))'
        r'(\b(?!0x|KB\d)(?=[A-Z]*\d)[A-Z0-9]{8,14}\b'
        # More serials listed after one label, separated by a comma, slash, "and" or "&". A bare space separates
        # only 10-12 character codes (Apple, HP), so a following model, image or error name stays. A following
        # line (up to three breaks below) counts only when it holds nothing but a code (an optional list mark
        # aside), so "RMA12345678 opened with Apple" on the next line stays.
        rf'(?:(?:\s*[,/]\s*|\s+(?:and|&)\s+){_LISTED_CODE.format(8, 14)}\b'
        rf'|[ \t]+{_LISTED_CODE.format(10, 12)}\b'
        rf'|(?:\r*\n[ \t]*+){{1,3}}+{_LIST_MARK}{_LISTED_CODE.format(8, 14)}(?=[ \t]*(?:[\r\n]|$)))*)',
        re.IGNORECASE),
    # The lookbehind starts a match only at the start of a run; without it every position of a
    # long unbroken cell was tried, quadratic in its length (2.6 s on a full 32k-character cell).
    # An apostrophe may sit inside the local part (o'brien@) but never starts it, so a quoted address keeps
    # its quote. A match may start after up to three quotes that open a value (', SQL '' and '''), never
    # after one inside a run (x'y, x''y), which would make each such start rescan the run.
    'email': re.compile(r"(?:mailto:)?(?<![\w.+%-])"
                        r"(?:(?<![\w.+%'-])|(?<=(?<![\w.+%'-])')|(?<=(?<![\w.+%'-])'')|(?<=(?<![\w.+%'-])'''))"
                        r"[\w.+%-][\w.+'%-]*(?:@|%40)[\w-]+(?:\.[\w-]+)+", re.IGNORECASE),
    'ticket_number': re.compile(r'\b(?:INC|RITM|REQ|PRB|CHG|SCTASK|TASK|CTASK|PTASK)[ #:_-]?\d{6,}\b', re.IGNORECASE),
    'phone': re.compile(r"""
        # A number may be glued to a lower-case word when it is a whole national (0...) or international (+...)
        # number: "call07700900123". Upper case stays out, so a serial or ticket code is not read as one.
        (?:(?<![\w.–-])|(?-i:(?<=[a-z]))(?=0\d{9,11}(?!\d)|\+\d))
        (?!0{6})                                         # a run of zeros is a placeholder id, not a number
        (?!(?:[01]\d|2[0-3])[0-5]\d[–-](?:[01]\d|2[0-3])[0-5]\d(?![\d–-]))   # a clock range (0900-1730) is a time
        (?!\d{1,2}[./–-]\d{1,2}[./–-]\d{2,4}(?![./–-]?\d))  # a day-first date (not 01.23.45.67.89) is not a number
        (?!\d{1,3}\.\d{1,3}\.\d{5,})                      # a build version (Office 16.89.24091630)
        (?:
            \+\d{1,3}\ ?(?:\(\d{1,4}\)\ ?)?(?:[ .–-]?\d){6,13}            # +44 (0)7700 900123, +7 (495) 123-45-67
          | (?:00\d{1,3}|0)(?:[ .–-]?\d){8,13}                          # 0044 7700 900123, 0161–496–0000
          | (?!\d{7,8}(?!\d))                                          # an unbroken 7 or 8 digits is a build or date
            (?:\d{1,3}[ .–-])?(?:\(\d{2,4}\)[ .–-]?|\d{2,4}[ .–-])?\d{3,4}[ .–-]?\d{4}   # 1-555-012-3456, 555-0123
          | \d{5}\ \d{5}                                               # 98765 43210
          | \d{10,13}                                                   # 5550123456
        )
        (?:\ ?(?:x|ext\.?)\ ?\d{1,5})?                  # extension
        # Stop before a time (12:30), not before "number: note". A dashed number of 3 and 4 digits is whole, so
        # a time glued to it ("555-0123:30") does not keep it.
        (?![\w–-]|(?<!\d{3}[.–-]\d{4}):\d{1,2}(?!\d))
        """, re.VERBOSE | re.IGNORECASE),
    # People's names where mail and forms put them: after a greeting that opens a line ("Hi Jane,"), after a sign-off
    # (on its line or alone on the next: "Thanks,\nJane Smith"), and in a contact field ("Caller: Smith, Jane").
    # A name is one to four capitalised words; words that address a group or a desk are not names.
    'greeting_name': re.compile(rf'(^[ \t]*+(?:hi|hello|hey|dear|good[ \t]+(?:morning|afternoon|evening))[ \t]+)'
                                rf'{_NAME}(?=[ \t]*[,!:;.]|[ \t]*$)', re.IGNORECASE | re.MULTILINE),
    'signoff_name': re.compile(rf'(^[ \t]*+(?:many[ \t]+thanks|thanks(?:[ \t]+again)?|thank[ \t]+you|thx|'
                               r'(?:kind|best|warm)[ \t]+regards|regards|best[ \t]+wishes|best|cheers|sincerely|br)'
                               rf'[ \t]*[,!.-]?(?:[ \t]+|[ \t]*\r*\n[ \t]*+))(?!{_NOT_NAME_LINE}){_NAME}'
                               r'(?=[ \t]*[!.]?[ \t]*(?:\r*\n|$))', re.IGNORECASE | re.MULTILINE),
    'contact_name': re.compile(r'(\b(?:caller|contact(?:[ \t]+person)?|requested[ \t]+(?:by|for)|reported[ \t]+by|'
                               r'opened[ \t]+by|submitted[ \t]+by|on[ \t]+behalf[ \t]+of|affected[ \t]+user|end[ \t]+user|'
                               r'full[ \t]+name|display[ \t]+name|user[ \t]+name)[ \t]*:[ \t]*+)'
                               rf'(?:{_NAME_WORD}[ \t]*,[ \t]*{_NAME}|{_NAME}'
                               r'|(?-i:[a-z][a-z0-9]*[._][a-z0-9._]*[a-z0-9]|[a-z]+\d+)\b)', re.IGNORECASE),
}
# A substring every match of a pattern contains, tested on the text as it stands when that pattern runs. Most
# cells hold none of them, so most of the 25 patterns are skipped; a skipped pattern is one whose sub() would have
# replaced nothing. Tests that read letters use the pattern's own IGNORECASE, which folds the same letters (the
# long s, the Kelvin sign). A pattern with no entry always runs.
_I = re.IGNORECASE
_HAS_PASS = re.compile(r'pass|pw', _I).search
_HAS_SECRET = re.compile(r'secret|key|token|psk|session', _I).search
_HAS_BEARER = re.compile(r'authorization|bearer', _I).search
_HAS_COOKIE = re.compile(r'cookie', _I).search
_HAS_USER_SWITCH = re.compile(r'/user:', _I).search
_HAS_CLI = re.compile(r'securestring|net|sshpass|dscl|security', _I).search
_HAS_SERIAL = re.compile(r'\b(?:serial|s/n|sn)', _I).search
_HAS_SERIAL_TABLE = re.compile(r'serial|s/?n\b', _I).search
_HAS_IP = re.compile(r'\d\.\d|::|(?:[0-9a-f]{1,4}:){7}', _I).search
_HAS_DIGIT = re.compile(r'\d').search
_HAS_HTTP = re.compile(r'https?://', _I).search
_HAS_GREETING = re.compile(r'\b(?:hi|hello|hey|dear|good)\b', _I).search
_HAS_SIGNOFF = re.compile(r'\b(?:thank|thanks|thx|regards|best|cheers|sincerely|br)\b', _I).search
_HAS_CONTACT = re.compile(r'caller|contact|requested|reported|opened|submitted|behalf|user|name', _I).search
NEEDS = {
    'url_userinfo': lambda t: '@' in t and '://' in t,
    'mount_userinfo': lambda t: '@' in t and '//' in t,
    'url_query': lambda t: ('?' in t or '#' in t) and _HAS_HTTP(t) is not None,
    'secret_param': lambda t: '=' in t,
    'recovery_key': lambda t: '-' in t or _HAS_DIGIT(t) is not None,
    'password': lambda t: _HAS_PASS(t) is not None,
    'password_attr': lambda t: '<' in t and _HAS_PASS(t) is not None,
    'secret_label': lambda t: _HAS_SECRET(t) is not None,
    'bearer': lambda t: _HAS_BEARER(t) is not None,
    'cookie': lambda t: ':' in t and _HAS_COOKIE(t) is not None,
    'user_switch': lambda t: _HAS_USER_SWITCH(t) is not None,
    'jwt': lambda t: 'eyJ' in t,
    'aws_key': lambda t: 'AKIA' in t or 'ASIA' in t,
    'cli_user': lambda t: '-u' in t and ':' in t,
    'cli_password': lambda t: _HAS_CLI(t) is not None,
    'user_path': lambda t: '/' in t or '\\' in t,
    'user_path_encoded': lambda t: '%2' in t,
    'account': lambda t: '@' in t or '\\' in t,
    'ip': lambda t: _HAS_IP(t) is not None,
    'serial_table': lambda t: _HAS_SERIAL_TABLE(t) is not None and ('---' in t or '<' in t),
    'serial': lambda t: _HAS_SERIAL(t) is not None,
    'email': lambda t: '@' in t or '%40' in t,
    'phone': lambda t: _HAS_DIGIT(t) is not None,
    'greeting_name': lambda t: _HAS_GREETING(t) is not None,
    'signoff_name': lambda t: _HAS_SIGNOFF(t) is not None,
    'contact_name': lambda t: ':' in t and _HAS_CONTACT(t) is not None,
}
_URL_END = re.compile(r'[\s,;<>"\'()\[\]{}|`]')
_URL_RUN = re.compile(r'https?://[^\s,;<>"\'()\[\]{}|`]*+', re.IGNORECASE)
# Same class and flags as the serial pattern's codes, so every code it matched is replaced (IGNORECASE also
# folds letters such as the long s and the Kelvin sign into A-Z).
_SERIAL_CODE = re.compile(r'(?<![\w\[])(?=[A-Z]*\d)[A-Z0-9]{8,14}(?!\w)', re.IGNORECASE)


def _serial(m: re.Match) -> str:
    return m.group(1) + _SERIAL_CODE.sub('[SERIAL]', m.group(2))


# A header cell that names a serial column, and a cell value to replace there: one with a digit (N/A, "-" and
# "unknown" stay), not already a placeholder.
_SERIAL_HEADER = re.compile(r'\s*(?:serial(?:[ _-]?(?:number|no\.?|#))?s?|s/?n)\s*', re.IGNORECASE)
_SERIAL_VALUE = re.compile(r'(?!\[)[^\s|<>]*\d[^\s|<>]*')
_TABLE_CELL = re.compile(r'(<t[dh]\b[^<>]*>)(.*?)(</t[dh]>)', re.IGNORECASE | re.DOTALL)
_DASH_RUN = re.compile(r'-{3,}')
_FIXED_VALUE = re.compile(r'[^\s]+')


def _serial_cell(text: str) -> str:
    return _SERIAL_VALUE.sub('[SERIAL]', text)


def _serial_table(m: re.Match) -> str:
    block = m.group(0)
    if block.lstrip().lower().startswith('<tr'):
        rows = re.split(r'(?i)(?=<tr\b)', block)
        rows = [r for r in rows if r]
        heads = [_SERIAL_HEADER.fullmatch(re.sub(r'<[^<>]*>', '', c.group(2))) is not None
                 for c in _TABLE_CELL.finditer(rows[0])]
        if not any(heads):
            return block
        out = [rows[0]]
        for row in rows[1:]:
            cells = iter(heads)
            out.append(_TABLE_CELL.sub(lambda c, cells=cells: c.group(1) + (
                _serial_cell(c.group(2)) if next(cells, False) else c.group(2)) + c.group(3), row))
        return ''.join(out)
    lines = block.split('\n')
    head, rule = lines[0], lines[1]
    if '|' in rule:
        cells = head.strip().strip('|').split('|')
        cols = [i for i, c in enumerate(cells) if _SERIAL_HEADER.fullmatch(c)]
        if not cols:
            return block
        lead = head.strip().startswith('|')
        for n in range(2, len(lines)):
            parts = lines[n].split('|')
            for i in cols:
                j = i + (1 if lead and lines[n].strip().startswith('|') else 0)
                if j < len(parts):
                    parts[j] = _serial_cell(parts[j])
            lines[n] = '|'.join(parts)
        return '\n'.join(lines)
    # Fixed width: each dash run is a column's width, and a cell is the value that starts inside it. The placeholder
    # is padded to the value's length, so the columns after it keep their place and a second scrub reads the same
    # cells.
    runs = [d.start() for d in _DASH_RUN.finditer(rule)] + [None]
    cols = [(a, b) for a, b in zip(runs, runs[1:]) if _SERIAL_HEADER.fullmatch(head[a:b] if b else head[a:])]
    if not cols:
        return block
    for n in range(2, len(lines)):
        lines[n] = _FIXED_VALUE.sub(
            lambda v: v.group(0) if v.group(0).startswith('[') or not any(
                a <= v.start() and (b is None or v.start() < b) for a, b in cols) or not _HAS_DIGIT(v.group(0))
            else '[SERIAL]'.ljust(len(v.group(0))), lines[n])
    return '\n'.join(lines)


def _user_path(m: re.Match) -> str:
    # /home/ or /Users/ inside an http(s) address is a page path; smb:// and plain paths stay home folders.
    # The address is the text after the last http(s):// with no space, comma, quote or bracket since, so
    # "(https://intranet/home/x)" and "url=https://..." count and "https://a,/Users/x" does not. Only the
    # 2 kB before the match are searched, so a long cell stays linear.
    before = m.string[max(0, m.start() - 2048):m.start()]
    low = before.lower()
    scheme = max(low.rfind('http://'), low.rfind('https://'))
    if scheme >= 0 and not _URL_END.search(before, scheme):
        return m.group(0)
    return m.expand(r'\1[USER_PATH]')


# Replacements other than [NAME]: a kept first group (the URL, "Serial:", "/Users/"), or [SECRET] for a secret
# matched whole.
KEEP_PREFIX = {
    'url_userinfo': r'\1[URL_USER]@',
    'mount_userinfo': r'\1[URL_USER]@',
    'url_query': r'\1\2[URL_QUERY]',
    'secret_param': r'\1[SECRET]',
    'recovery_key': '[SECRET]',
    'password': r'\1[SECRET]',
    'password_attr': r'\1[SECRET]',
    'secret_label': r'\1[SECRET]',
    'bearer': r'\1[SECRET]',
    'cookie': r'\1[SECRET]',
    'user_switch': r'\1[ACCOUNT]',
    'jwt': '[SECRET]',
    'aws_key': '[SECRET]',
    'cli_user': r'\1[SECRET]',
    'cli_password': r'\1[SECRET]',
    'user_path': _user_path,
    'user_path_encoded': r'\1[USER_PATH]',
    'mac_labelled': r'\1[MAC_ADDRESS]',
    'serial_table': _serial_table,
    'serial': _serial,
    'greeting_name': r'\1[NAME]',
    'signoff_name': r'\1[NAME]',
    'contact_name': r'\1[NAME]',
}
_ALWAYS = lambda t: True
# (name, pattern, replacement, test) in scrub order.
_PLAN = [(name, pat, KEEP_PREFIX.get(name, f'[{name.upper()}]'), NEEDS.get(name, _ALWAYS))
         for name, pat in SCRUB_PATTERNS.items()]
FREE_TEXT_COLUMNS = ['Short description', 'Description', 'Additional comments', 'Work notes', 'Close notes']
# For the explorer's scrub help and the methodology note; README's Privacy section lists every form.
SCRUB_SUMMARY = ('emails, accounts, phone numbers, ticket numbers, IP and MAC addresses, URL log-ins, queries and '
                 'fragments, passwords, secret and API keys, tokens and cookies, disk recovery keys, serial numbers, '
                 "the user names in home-folder paths and people's names after a greeting, a sign-off or a contact "
                 'field')


# Mail and web pages put no-break and other Unicode spaces where the patterns expect a space or tab ("password:\xa0x",
# "+44\xa07700\xa0900123"). Each becomes one plain space, so positions in the text stay the same for pii_spans.
_SPACES = dict.fromkeys(map(ord, '\u00a0\u1680\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009'
                                 '\u200a\u202f\u205f\u3000'), ' ')


def scrub(text):
    """Replace personal data and ticket numbers with placeholders. Non-strings pass through. Unicode spaces come
    out as plain spaces."""
    if not isinstance(text, str):
        return text
    text = text.translate(_SPACES)
    # A later pattern can shorten text an earlier one reads (a phone inside a serial's label gap), so repeat
    # until nothing changes. Two passes settle every case found so far; the rest is a margin.
    for _ in range(5):
        before = text
        for _, pat, repl, needs in _PLAN:
            if needs(text):
                text = pat.sub(repl, text)
        if text == before:
            break
    return text


# Identifier columns kept by the internal outputs (workbook, explorer CSV); the snapshot never shows them.
IDENTIFIER_COLUMNS = ('asset_id',)


def scrub_frame(df: pd.DataFrame, keep: tuple[str, ...] = ()) -> pd.DataFrame:
    """Every text column scrubbed except those named in keep (identifiers such as asset_id).

    An identifier is not free text: a numeric asset tag of 7 to 13 digits reads as a phone number and every one
    became [PHONE], leaving an asset sheet with no assets in it.
    """
    out = df.copy()
    # By position: a frame may carry two columns with one name.
    for i in range(out.shape[1]):
        if out.columns[i] in keep:
            continue
        col = out.iloc[:, i]
        cat = isinstance(col.dtype, pd.CategoricalDtype)
        if cat:
            # Scrubbed as text and rebuilt, so unused categories do not keep raw values in the metadata.
            col = col.astype(object)
        if col.dtype == object or pd.api.types.is_string_dtype(col):
            # Template lines and repeated contact details recur across rows; scrub each distinct string once.
            done = {v: scrub(v) for v in {x for x in col if isinstance(x, str)}}
            col = col.map(lambda v, done=done: done.get(v, v) if isinstance(v, str) else v)
            out.isetitem(i, col.astype('category') if cat else col)
    return out


def pii_hits(df: pd.DataFrame, cols=None) -> Counter:
    """Rows (per column) containing each kind of PII."""
    c: Counter = Counter()
    for col in cols if cols is not None else df.columns:
        for v in df[col].dropna().astype(str):
            for name, pat in PII_PATTERNS.items():
                if pat.search(v):
                    c[name] += 1
    return c


def pii_spans(text: str) -> list[tuple[int, int]]:
    """Raw-text ranges that scrub() replaces, overlaps merged, in order: a caller cutting the text can keep every
    replacement whole.

    The passes of scrub() are replayed, not each pattern run once on the raw text: a label can reach its serial
    only after an address between them became [EMAIL], and that serial is part of a range here too. Each
    character of the working text carries the raw range it stands for, so a later match maps back.
    """
    # A URL is kept whole as well: _user_path leaves a page path (https://wiki/home/x) alone only when it can
    # see the scheme, so a cut between them would turn the path into a home folder and swallow what follows.
    found = _replay(text)[1] + [m.span() for m in _URL_RUN.finditer(text)]
    merged: list[tuple[int, int]] = []
    for a, b in sorted(found):
        if merged and a < merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def _replay(text: str) -> tuple[str, list[tuple[int, int]]]:
    """scrub(), keeping the raw range of every replacement. Its text must equal scrub(text); a test holds them
    together."""
    cur, lo, hi = text.translate(_SPACES), list(range(len(text))), list(range(1, len(text) + 1))
    found = []
    for _ in range(5):
        before = cur
        for _, pat, repl, needs in _PLAN:
            if not needs(cur):
                continue
            parts, nlo, nhi, last = [], [], [], 0
            for m in pat.finditer(cur):
                a, b = m.span()
                new = repl(m) if callable(repl) else m.expand(repl)
                if a == b or new == m.group(0):
                    continue
                ra, rb = lo[a], hi[b - 1]
                found.append((ra, rb))
                parts += [cur[last:a], new]
                nlo += lo[last:a] + [ra] * len(new)
                nhi += hi[last:a] + [rb] * len(new)
                last = b
            if parts:
                cur = ''.join(parts) + cur[last:]
                lo, hi = nlo + lo[last:], nhi + hi[last:]
        if cur == before:
            break
    return cur, found


# Upper case only: split_asset upper-cases every ID, and a lower-case export file name such as snow-20261201.xlsx
# in the methodology section must not block the snapshot.
ASSET_ID = re.compile(r'\b[A-Z]{2,4}-\d{5,}\b')


def export_hits(text: str) -> dict[str, list[str]]:
    """What the snapshot and findings report checks refuse, loaded asset IDs aside: every scrub pattern and the
    asset ID shape."""
    ids = list(dict.fromkeys(ASSET_ID.findall(text)))[:5]
    return pii_in_text(text) | ({'asset_id': ids} if ids else {})


# What each kind export_hits names reads as, for messages a user acts on.
KIND_WORDS = {
    'url_userinfo': 'a log-in in a URL', 'mount_userinfo': 'a log-in in a share path', 'url_query': 'a URL query',
    'secret_param': 'a secret in a URL', 'recovery_key': 'a disk recovery key', 'password': 'a disclosed password',
    'password_attr': 'a disclosed password', 'secret_label': 'a disclosed secret or key',
    'bearer': 'an authorization token', 'cookie': 'a cookie', 'user_switch': 'an account name', 'jwt': 'a token',
    'aws_key': 'an access key', 'cli_user': 'a log-in on a command line',
    'cli_password': 'a password on a command line', 'user_path': 'a home-folder path',
    'user_path_encoded': 'a home-folder path', 'account': 'an account name', 'mac_address': 'a MAC address',
    'mac_labelled': 'a MAC address', 'ip': 'an IP address', 'serial': 'a serial number',
    'serial_table': 'a serial number',
    'email': 'an email address', 'ticket_number': 'a ticket number', 'phone': 'a phone number',
    'greeting_name': "a person's name", 'signoff_name': "a person's name", 'contact_name': "a person's name",
    'asset_id': 'an asset ID',
}
# The usual rewording for text someone wrote on purpose (a rule name, a play), where the hit is a false one.
FIXES = {
    'ip': 'write a four-part version another way, such as 10.2.3 build 4',
    'phone': 'write a count with a thousands separator, or group the digits another way',
    'asset_id': 'write the dash as a space, such as ISO 27001',
    'password': 'leave out the colon, "is" or dash after the label',
    'secret_label': 'leave out the colon, "is" or dash after the label',
}


def describe(found: dict[str, list[str]], fixes: bool = True) -> str:
    """export_hits in words: "'10.2.3.4' reads as an IP address (write a four-part version another way, ...)"."""
    return '; '.join(f'{", ".join(map(repr, v))} reads as {KIND_WORDS.get(k, k)}'
                     + (f' ({FIXES[k]})' if fixes and k in FIXES else '') for k, v in found.items())


def pii_in_text(text: str) -> dict[str, list[str]]:
    # finditer, not findall: findall returns the capture group of patterns that have one, not the match.
    text = text.translate(_SPACES)
    return {name: list(dict.fromkeys(m.group(0) for m in pat.finditer(text)))[:5]
            for name, pat, _, needs in _PLAN if needs(text) and pat.search(text)}
