import unittest,tempfile
from unittest.mock import patch
from pathlib import Path
import launcher as l, panel as p

class Worlds(unittest.TestCase):
    def test_independent_sessions(self):
        with tempfile.TemporaryDirectory() as d, patch.multiple(l, HOME=None,WORLD=None,NAME=None,REF=None,URL=str(Path(d)/'server.git'),running=lambda:False), patch.multiple(p,DATA=Path(d)/'sync',SAVES=Path(d)/'saves',clouds=lambda:[],view={'remote':{}}):
            l.run('git','init','--bare',l.URL)
            for name in ('Nordheim','Łódź'):
                p.select(name)
                body=b'*\0\0\0'+bytes([len(name.encode())])+name.encode()+bytes(36)
                files={'_main.1.fwl2':len(body).to_bytes(4,'little')+body,
                       '_main.1.db2':b'data','_main.1.ok':bytes(4),
                       '_main.1.chunks':b'*\0'+bytes(4)+l.struct.pack('<IBBBiI',1,30,12,1,4,55),
                       '0c_1e__1_4.chunk':b'chunk'}
                l.push(l.commit(None,files,{},'test'))
            p.refresh()
            self.assertEqual({r['name'] for r in p.scan()},{'Nordheim','Łódź'})
            p.select('Nordheim')
            sha=l.acquire('mac')
            p.select('Łódź')
            self.assertFalse(p.inspect('Łódź')['host'])
            sha2=l.acquire('win')
            self.assertNotEqual(sha,sha2)
            l.finish(sha2,'win')
            p.select('Nordheim')
            self.assertEqual(p.inspect('Nordheim')['host'],'mac')
            l.finish(sha,'mac')
            self.assertFalse(p.valid('../world'))
            self.assertFalse(p.valid('CON'))
