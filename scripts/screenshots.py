#!/usr/bin/env python3
"""Regenerate the README screenshots in docs/screenshots from the bundled synthetic export.

    .venv/bin/python scripts/screenshots.py

Needs Google Chrome. Starts its own Streamlit server on a spare port and drives
headless Chrome over the DevTools protocol. Streamlit keeps loaded data per browser
session, so the script loads the sample once and then moves between screens with
the sidebar links instead of fresh URLs.
"""
import base64
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from websockets.sync.client import connect

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'docs' / 'screenshots'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
WIDTH, HEIGHT = 1440, 1000

# (file name, url path, text that must be on screen before capture)
SHOTS = [
    ('focus', 'focus', 'How themes are ranked'),
    ('overview', 'overview', 'Weekly trend'),
    ('theme-detail', 'theme', 'Sub-themes'),
    ('release-impact', 'releases', 'Rollout ranking'),
    ('repeat-devices', 'repeats', 'Top assets'),
    ('ticket-explorer', 'explorer', 'Ticket explorer'),
    ('rule-tuning', 'rules', 'Rule tuning'),
]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
        return s.getsockname()[1]


def wait_http(url: str, timeout: float = 60) -> None:
    end = time.time() + timeout
    while time.time() < end:
        try:
            urllib.request.urlopen(url, timeout=2)
            return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f'Timed out waiting for {url}')


class Page:
    def __init__(self, ws):
        self.ws = ws
        self.n = 0

    def call(self, method: str, **params):
        self.n += 1
        self.ws.send(json.dumps({'id': self.n, 'method': method, 'params': params}))
        while True:
            msg = json.loads(self.ws.recv())
            if msg.get('id') == self.n:
                if 'error' in msg:
                    raise RuntimeError(f'{method}: {msg["error"]}')
                return msg.get('result', {})

    def js(self, expr: str):
        r = self.call('Runtime.evaluate', expression=expr, returnByValue=True, awaitPromise=True)
        return r.get('result', {}).get('value')

    def wait_for(self, text: str, timeout: float = 60) -> None:
        # Streamlit shows a status widget while a script run is in progress; wait for the
        # expected text and for that widget to clear, then let Plotly finish drawing.
        check = (f"document.body.innerText.includes({json.dumps(text)}) && "
                 "!document.querySelector('[data-testid=\"stStatusWidget\"] [data-testid=\"stSpinner\"], "
                 "[data-testid=\"stSpinner\"]')")
        end = time.time() + timeout
        while time.time() < end:
            if self.js(check):
                time.sleep(2.5)
                return
            time.sleep(0.5)
        raise SystemExit(f'Timed out waiting for "{text}"')

    def click_button(self, label: str) -> None:
        ok = self.js(f"""(() => {{
            const b = [...document.querySelectorAll('button')].find(b => b.innerText.trim() === {json.dumps(label)});
            if (b) b.click();
            return !!b;
        }})()""")
        if not ok:
            raise SystemExit(f'No button "{label}"')

    def nav(self, url_path: str) -> None:
        ok = self.js(f"""(() => {{
            const a = [...document.querySelectorAll('[data-testid="stSidebarNav"] a')]
                .find(a => new URL(a.href).pathname.endsWith('/{url_path}'));
            if (a) a.click();
            return !!a;
        }})()""")
        if not ok:
            raise SystemExit(f'No sidebar link to {url_path}')

    def shot(self, name: str) -> None:
        # The rules folder is shown as an absolute path; keep the capturing machine's home folder out.
        self.js(f"""(() => {{
            const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
            while (w.nextNode()) w.currentNode.nodeValue = w.currentNode.nodeValue.split({json.dumps(str(ROOT) + '/')}).join('');
        }})()""")
        r = self.call('Page.captureScreenshot', format='png')
        path = OUT / f'{name}.png'
        path.write_bytes(base64.b64decode(r['data']))
        print(f'wrote {path.relative_to(ROOT)}')


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    app_port, cdp_port = free_port(), free_port()
    profile = tempfile.mkdtemp(prefix='ta-shots-')
    # The app's own cache would take the bundled sample as the user's last files and prune their cached runs.
    cache = Path(profile) / 'app-cache'
    server = chrome = None
    try:
        server = subprocess.Popen(
            [str(ROOT / '.venv' / 'bin' / 'streamlit'), 'run', 'ticket_analysis/app/streamlit_app.py',
             '--server.address', '127.0.0.1', '--server.port', str(app_port),
             '--server.headless', 'true', '--browser.gatherUsageStats', 'false'],
            cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env={**os.environ, 'TICKET_ANALYSIS_CACHE': str(cache), 'TICKET_ANALYSIS_DEMO': '1'})
        # Inside the try: a missing Chrome must still stop the server and remove the profile.
        chrome = subprocess.Popen(
            [CHROME, '--headless=new', f'--remote-debugging-port={cdp_port}', f'--user-data-dir={profile}',
             '--no-first-run', '--no-default-browser-check', '--hide-scrollbars', 'about:blank'],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        base = f'http://127.0.0.1:{app_port}'
        wait_http(base + '/_stcore/health')
        wait_http(f'http://127.0.0.1:{cdp_port}/json/version')
        targets = json.load(urllib.request.urlopen(f'http://127.0.0.1:{cdp_port}/json/list'))
        ws_url = next(t for t in targets if t['type'] == 'page')['webSocketDebuggerUrl']
        with connect(ws_url, max_size=None) as ws:
            capture(Page(ws), base)
    finally:
        for proc in (chrome, server):
            if proc is None:
                continue
            proc.terminate()
            try:
                proc.wait(10)
            except subprocess.TimeoutExpired:
                proc.kill()
        shutil.rmtree(profile, ignore_errors=True)


def capture(page: Page, base: str) -> None:
    page.call('Emulation.setDeviceMetricsOverride', width=WIDTH, height=HEIGHT,
              deviceScaleFactor=1, mobile=False)
    page.call('Emulation.setEmulatedMedia', features=[{'name': 'prefers-color-scheme', 'value': 'light'}])
    # Load data is the default page, so it lives at / rather than /load.
    page.call('Page.navigate', url=base + '/')
    page.wait_for('Load the bundled synthetic export')
    page.click_button('Load the bundled synthetic export')
    page.wait_for('Validation summary', timeout=120)
    page.shot('load-data')
    for name, path, text in SHOTS:
        page.nav(path)
        page.wait_for(text)
        page.js("document.querySelectorAll('[data-testid=\"stMain\"], section.main').forEach(e => e.scrollTo(0, 0))")
        page.shot(name)


if __name__ == '__main__':
    sys.exit(main())
