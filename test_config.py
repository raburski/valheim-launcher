from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
import launcher as l
import panel as p


class Configuration(TestCase):
    def test_parse(self):
        for value in ('team/saves', 'https://github.com/team/saves.git', 'git@github.com:team/saves', 'https://github.com/team/saves/'):
            self.assertEqual(p.parse_repo(value),'team/saves')
        for value in ('https://example.org/x/y','a/..','git@example.org:x/y','https://token@github.com/x/y','a/b/c','user/save?token=x','a/.git'):
            with self.assertRaises(RuntimeError):
                p.parse_repo(value)
        self.assertEqual(p.branch('Northern Lights'),'refs/heads/world/Northern%20Lights')

    def test_switch_and_restart(self):
        with TemporaryDirectory() as tmp, patch.multiple(p,DATA=Path(tmp),CONFIG=Path(tmp)/'config.json',view={}), patch.multiple(l,REPO='',URL=''), patch.object(l,'identity',return_value='user'),patch.object(p,'discover',return_value={'Nordheim':{}}):
            p.configure('https://github.com/team/one')
            original=p.repo_dir()
            with patch.object(l,'identity',side_effect=RuntimeError('no permission')), self.assertRaises(RuntimeError):
                p.configure('team/two')
            self.assertEqual(l.REPO,'team/one')
            p.bind('')
            p.load_config()
            self.assertEqual(l.REPO,'team/one')
            p.configure('team/two')
            self.assertNotEqual(original,p.repo_dir())
            self.assertEqual(l.URL,'https://github.com/team/two.git')
