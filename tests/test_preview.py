import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import panel as p


class SessionPreview(TestCase):
    def setUp(self):
        self.head = 'a'*40
        self.view = {'repo':'group/save','remote':{'Coast':{'head':self.head,'checking':True}}}
        self.entries = list(self.view['remote'].items())
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        mocks = patch.multiple(p, DATA=self.data, view=self.view)
        mocks.start()
        self.addCleanup(mocks.stop)

    def preview(self):
        p.preview_sessions('group/save', self.entries)
        return self.view['remote']['Coast']

    def test_free_session_without_download(self):
        with patch.object(p.l,'run',return_value=b'{}') as gh, patch.object(p.l,'fetch') as fetch:
            self.assertTrue(self.preview()['checked'])
            self.assertIn('repos/group/save/contents/session.json?ref='+self.head, gh.call_args.args)
            fetch.assert_not_called()

    def test_recovery(self):
        state = self.data/'repos/group/save/worlds/Coast/state.json'
        state.parent.mkdir(parents=True)
        state.write_text(json.dumps({'head':self.head,'ready':True}))
        with patch.object(p.l,'run',return_value=b'{"user":"alex","since":"today"}'):
            self.assertTrue(self.preview()['own'])

    def test_invalid_is_unknown(self):
        with patch.object(p.l,'run',return_value=b'{"error":"oops"}'):
            self.assertEqual(self.preview(), {'unavailable': True})

    def test_newer_status_wins(self):
        def late(*args, **kwargs):
            self.view['remote']['Coast'] = {'host':'new host'}
            return b'{}'
        with patch.object(p.l,'run',side_effect=late):
            self.assertEqual(self.preview(), {'host':'new host'})
