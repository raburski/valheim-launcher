import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from unittest import TestCase

import panel

ROOT = Path(__file__).resolve().parents[1]


class PackageTests(TestCase):
    def test_mac_assets_match_sources(self):
        resources = ROOT/'Przystan.app/Contents/Resources'
        for name in ('panel.py', 'launcher.py', 'panel.html', 'panel.css', 'panel.js'):
            self.assertEqual((ROOT/'src'/name).read_text(), (resources/name).read_text(), name)

    def test_browser_panel(self):
        page = panel.render_page()
        self.assertNotIn(b'/* css */', page)
        self.assertNotIn(b'/* js */', page)
        self.assertIn(b'function render()', page)
        self.assertIn(b'prefers-color-scheme', page)

    def test_windows_entry_from_another_directory(self):
        # Test the .pyw entry and its relative imports without invoking Steam or a browser.
        with TemporaryDirectory() as home:
            env = dict(os.environ, HOME=home, USERPROFILE=home, LOCALAPPDATA=home+'/AppData/Local')
            result = subprocess.run(
                [sys.executable, '-E', str(ROOT/'Przystan Windows.pyw'), '--native'],
                cwd=home, env=env, input=b'{}\n', capture_output=True, check=True, timeout=10)
            self.assertEqual(json.loads(result.stdout)['repo'], '')
