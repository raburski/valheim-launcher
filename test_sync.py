import tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import launcher as l

class Session(unittest.TestCase):
    def test_handoff(self):
        with tempfile.TemporaryDirectory() as d, patch.object(l,'NAME','Nordheim'), patch.object(l,'REF','refs/heads/world/Nordheim'), patch.object(l,'running',return_value=False), patch.object(l,'HOME'), patch.object(l,'WORLD'), patch.object(l,'URL'):
            root=Path(d).resolve()
            l.URL=str(root/'remote.git')
            l.run('git','init','--bare',l.URL)
            def pc(user):
                l.HOME=root/user
                l.WORLD=l.HOME/'worlds_local'/l.NAME
                l.setup()
            pc('mac')
            data={
                '_main.76.fwl2':(36).to_bytes(4,'little')+b'*\0\0\0\x08Nordheim'+bytes(23),
                '_main.76.db2':b'a\r\nb\x00','_main.76.ok':bytes(4),
                '_main.76.chunks':b'*\0'+bytes(4)+l.struct.pack('<IBBBiI',1,30,12,1,4,55),
                '0c_1e__1_4.chunk':b'fixture'}
            with self.assertRaises(RuntimeError):
                l.verify({k:v for k,v in data.items() if not k.endswith('.chunk')})
            start=l.commit(None,data,{},'seed')
            l.push(start)
            mac=l.acquire('mac')
            self.assertEqual(l.local(),data)
            pc('win')
            with self.assertRaises(RuntimeError):
                l.acquire('win')
            with self.assertRaises(RuntimeError):
                l.push(l.commit(start,data,{'user':'win'},'race'))
            pc('mac')
            (l.WORLD/'0c_1e__1_4.chunk').write_bytes(b'change')
            with patch.object(l,'push',side_effect=RuntimeError('offline')),self.assertRaises(RuntimeError):
                l.finish(mac,'mac')
            self.assertEqual(l.fetch()[0],mac)
            l.finish(mac,'mac')
            pc('win')
            win=l.acquire('win')
            self.assertEqual(l.local()['0c_1e__1_4.chunk'],b'change')
            (l.WORLD/'0c_1e__1_4.chunk').write_bytes(b'change2')
            l.finish(win,'win')
            pc('mac')
            with self.assertRaises(RuntimeError):
                l.finish(mac,'mac')
            l.acquire('mac')
            self.assertEqual(l.local()['0c_1e__1_4.chunk'],b'change2')
            self.assertEqual(next((l.HOME/'backups').glob('*/*.chunk')).read_bytes(),b'change')

if __name__=='__main__':
    unittest.main()
