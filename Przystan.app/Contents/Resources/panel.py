import json, os, re, shutil, threading, time, secrets, sys, webbrowser, subprocess
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import launcher as l

ROOT=Path(__file__).resolve().parent
SAVES=l.WORLD
DATA=l.HOME
CONFIG=DATA/'config.json'
PREFIX='refs/heads/world/'
TOKEN=secrets.token_hex(24)
guard=threading.RLock()
view={'repo':'','busy':False,'msg':'','error':False,'remote':{},'confirm':'','worlds':[]}
last=time.monotonic()

def valid(name):
    return (isinstance(name,str) and 0<len(name.encode())<100 and
            re.fullmatch(r'[\w -]+',name) and name==name.strip() and
            not re.search('_backup|_old$',name,re.I) and
            not re.fullmatch('CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9]',name,re.I))

def branch(name):
    l.check(valid(name),'Nieobsługiwana nazwa świata.')
    return PREFIX+name.replace(' ','%20')

def parse_repo(value):
    value=value.strip().rstrip('/')
    m=re.fullmatch(r'(?:(?:https://github[.]com/|git@github[.]com:))?([a-z0-9][a-z0-9-]{0,38})/([a-z0-9_.-]{1,104})',value,re.I|re.ASCII)
    l.check(m,'Wklej adres https://github.com/organizacja/repo lub wpisz właściciel/repo.')
    repo=re.sub(r'(?i)[.]git$','',m[2])
    l.check(repo not in ('','.','..') and len(repo)<=100,'Nieprawidłowa nazwa repozytorium.')
    return m[1]+'/'+repo

def bind(repo):
    l.REPO=repo
    l.URL='https://github.com/'+repo+'.git' if repo else ''

def repo_dir():
    return DATA/'repos'/l.REPO.lower()

def configure(value):
    repo=parse_repo(value)
    previous=l.REPO
    bind(repo)
    try:
        l.identity()
        names=discover()
        CONFIG.parent.mkdir(parents=True,exist_ok=True)
        tmp=CONFIG.with_suffix('.'+secrets.token_hex(6)+'.tmp')
        tmp.write_text(json.dumps({'repo':repo}),encoding='utf8')
        tmp.replace(CONFIG)
    except Exception:
        bind(previous)
        raise
    update(repo=repo,remote=names,msg='')

def load_config():
    if CONFIG.is_file():
        bind(parse_repo(json.loads(CONFIG.read_text(encoding='utf8'))['repo']))
        update(repo=l.REPO)

def select(name):
    l.REF=branch(name)
    l.NAME=name
    l.WORLD=SAVES/name
    l.HOME=repo_dir()/'worlds'/name
    for p in (l.HOME,l.WORLD):
        l.check(not p.is_symlink() and (not p.exists() or p.resolve().name==name),
                'Konflikt nazw folderów lub dowiązanie.')
    l.setup()

def clouds():
    if l.WIN:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,r'Software\Valve\Steam') as key:
                steam=Path(winreg.QueryValueEx(key,'SteamPath')[0])
        except OSError:
            steam=Path(os.environ.get('ProgramFiles(x86)','C:/Program Files (x86)'))/'Steam'
    else:
        steam=l.BASE/'Steam'
    return list((steam/'userdata').glob('*/892970/remote/worlds'))

def scan():
    rows={}
    def add(name,source,num=''):
        if not name or '_backup' in name.lower() or name.lower().endswith('.old'):
            return
        rows.setdefault(name,{'name':name,'source':source,'num':num,'share':bool(num and valid(name))})
    for name in view['remote']:
        add(name,'GitHub')
    for folder in [SAVES,*clouds()]:
        source='Lokalnie' if folder==SAVES else 'Steam Cloud'
        for p in folder.glob('*'):
            if p.is_dir() and not p.is_symlink():
                nums=[int(m[1]) for f in p.glob('_main.*.ok') if (m:=l.MAIN.fullmatch(f.name))]
                if nums:
                    if source=='Lokalnie' and p.name in rows:
                        rows[p.name]['num']=str(max(nums))
                    add(p.name,source,str(max(nums)))
            elif p.suffix=='.fwl' and p.with_suffix('.db').is_file():
                add(p.stem,source)
    return list(rows.values())

def update(**kw):
    with guard:
        view.update(kw)

def report(msg):
    update(msg=msg)

def discover():
    l.HOME=repo_dir()/'catalog'
    l.setup()
    names={}
    for line in l.git('ls-remote','--heads',l.URL,'refs/heads/world',PREFIX+'*','refs/heads/worlds/*').decode().splitlines():
        head,ref=line.split('\t',1)
        l.check(ref.startswith(PREFIX),'Starszy układ gałęzi. Przenieś zapisy do world/Nazwa przed połączeniem.')
        name=ref[len(PREFIX):].replace('%20',' ')
        l.check(valid(name) and branch(name)==ref,'Nieobsługiwana gałąź świata: '+ref)
        l.check(name.casefold() not in {n.casefold() for n in names},'Kolizja nazw światów.')
        names[name]={'head':head,'checking':True}
    return names

def read_session(repo, name, head):
    # Use the exact revision reported by ls-remote, without downloading world data.
    body = l.run('gh', 'api', '--hostname', 'github.com',
                 f'repos/{repo}/contents/session.json?ref={head}',
                 '-H', 'Accept: application/vnd.github.raw+json', timeout=15)
    lock = json.loads(body)
    if not isinstance(lock, dict) or (lock and not (
        isinstance(lock.get('user'), str) and lock['user'] and
        isinstance(lock.get('since'), str)
    )):
        raise ValueError('Invalid session metadata')
    own = False
    path = DATA/'repos'/repo.lower()/'worlds'/name/'state.json'
    if lock and path.is_file():
        local = json.loads(path.read_text(encoding='utf8'))
        own = local.get('head') == head and local.get('ready') is True
    return {'head':head, 'host':lock.get('user',''), 'since':lock.get('since',''),
            'own':own, 'checked':True}


def preview_sessions(repo, entries):
    for name, entry in entries:
        with guard:
            if view['repo'] != repo or view['remote'].get(name) is not entry:
                continue
        try:
            status = read_session(repo, name, entry['head'])
        except (OSError, ValueError, RuntimeError, AttributeError, subprocess.TimeoutExpired):
            status = {'unavailable':True}
        with guard:
            # A newer refresh, reservation or manual check takes precedence.
            if view['repo'] == repo and view['remote'].get(name) is entry:
                view['remote'][name] = status


def refresh():
    report('Szukam wspólnych światów na GitHubie…')
    update(remote=discover())
    report('')

def console():
    print('Przystań • Valheim')
    print('1  Graj solo lub hostuj\n2  Dołącz do gry\n3  Odzyskaj sesję\n4  Sprawdź status\n5  Zmień repozytorium\n0  Wyjdź')
    choice=input('Wybór: ').strip()
    if choice=='2':
        action('join','','')
        print(view['msg'])
        return
    if choice not in ('1','3','4','5'):
        return
    load_config()
    if not l.REPO or choice=='5':
        configure(input('Prywatne repozytorium GitHub z zapisami (właściciel/repo): '))
        print(view['msg'])
        if choice=='5':
            return
    user=l.identity()
    refresh()
    names=list(view['remote'])
    l.check(names,'Brak światów. Udostępnij pierwszy w panelu.')
    for i,name in enumerate(names,1):
        print(i,name)
    n=int(input('Numer świata: '))
    l.check(1<=n<=len(names),'Nieprawidłowy numer.')
    select(names[n-1])
    with l.mutex():
        if choice=='1':
            l.play(l.acquire(user),user)
        elif choice=='3':
            l.recover(user)
        else:
            status=inspect(l.NAME)
            print('Zapis #'+status['number'],status['host'] or 'Wolny')

def inspect(name):
    head,lock=l.fetch()
    files=l.download(head)
    status={'number':l.verify(files),'host':lock.get('user',''),'since':lock.get('since',''),
            'own':bool(lock and l.state().get('head')==head and l.state().get('ready')),'head':head}
    update(remote={**view['remote'],name:status})
    return status

def action(a,name,proof):
    if a=='new':
        l.closed()
        l.launch()
        report('Utwórz lokalny świat w grze, zapisz go i po wyjściu odśwież listę.')
        return
    if a in ('local','join'):
        l.closed()
        l.launch()
        report('W grze wybierz Dołącz do gry → Znajomi.' if a=='join' else
               'W Valheimie wybierz '+name+'. Aby hostować, zaznacz Start Server. GitHub pozostaje bez zmian.')
        return
    l.check(shutil.which('git') and shutil.which('gh'),'Brakuje Git lub GitHub CLI. Zobacz README.')
    report('Sprawdzam dostęp do prywatnego repozytorium…')
    if a=='connect':
        configure(proof)
        return
    user=l.identity()
    if a=='refresh':
        refresh()
        return
    select(name)
    with l.mutex():
        report('Sprawdzam świat '+name+'…')
        if a=='status':
            inspect(name)
            report('')
        elif a=='publish':
            l.closed()
            f=l.local()
            n=l.verify(f)
            l.check(not l.git('ls-remote',l.URL,l.REF),'Świat już istnieje. Odśwież listę.')
            sha=l.commit(None,f,{},user+' • '+name+' #'+n)
            l.closed()
            l.check(l.local()==f,'Świat zmienił się podczas przygotowania.')
            l.push(sha)
            l.save_state(baseline=l.digest(f))
            inspect(name)
            report('Udostępniono świat „'+name+'”.')
        elif a=='host':
            def approve(before,head):
                if proof!=before+head:
                    update(confirm=before+head)
                    raise RuntimeError('Wykryto inne lokalne zmiany. Jeśli chcesz je zachować w grze, przerwij.')
            report('Pobieram świat i rezerwuję sesję…')
            sha=l.acquire(user,approve)
            update(remote={**view['remote'],name:{'host':user,'own':True,'head':sha}})
            l.play(sha,user,report)
            update(remote={**view['remote'],name:{'host':'','number':l.verify(l.local())}})
            report('Wysłano zapis „'+name+'”.')
        elif a in ('finish','unlock'):
            l.closed()
            head,lock=l.fetch()
            l.check(head==proof and lock,'Sesja zmieniła się. Sprawdź status ponownie.')
            if a=='finish':
                l.finish(head,user)
            else:
                l.push(l.commit(head,l.download(head),{},'Odblokowanie • '+user+' • '+l.stamp()))
                if l.state().get('head')==head:
                    l.save_state()
            inspect(name)
            report('Zapis wysłany. Świat wolny.' if a=='finish' else 'Odblokowano bez wysyłania zmian.')

def worker(a,name,proof):
    try:
        action(a,name,proof)
    except Exception as exc:
        update(error=True,msg=str(exc)[:600]+'  '+('Sprawdź status przed ponowną próbą.' if a=='host' else ''))
    finally:
        try:
            if a not in ('refresh','connect') or not view['error']:
                update(worlds=scan())
        except OSError as exc:
            update(error=True,msg='Nie udało się odczytać listy światów. '+str(exc))
        finally:
            with guard:
                update(busy=False)
                if a in ('connect','refresh') and not view['error']:
                    entries = list(view['remote'].items())
                    threading.Thread(target=preview_sessions, args=(view['repo'],entries),
                                     daemon=True).start()

def start(a,name,proof):
    with guard:
        l.check(not view['busy'],'Trwa operacja.')
        l.check(view['repo'] or a in ('connect','join','local'),'Najpierw połącz repozytorium.')
        row=next((r for r in view['worlds'] if r['name']==name),None)
        if a not in ('join','refresh','connect','new'):
            l.check(row and ((row['source']=='GitHub' and a in ('status','host','finish','unlock')) or
                    (row['source']!='GitHub' and a=='local') or
                    (a=='publish' and row['source']=='Lokalnie' and row['share'])), 'Odśwież listę światów.')
        update(target=name if a not in ('refresh','connect','join','new') else '',busy=True,msg='Przygotowuję…',error=False,confirm='')
        threading.Thread(target=worker,args=(a,name,proof)).start()

def render_page():
    page=(ROOT/'panel.html').read_text(encoding='utf8')
    for ext in ('css','js'):
        page=page.replace('/* '+ext+' */',(ROOT/('panel.'+ext)).read_text(encoding='utf8'))
    return page.encode('utf8')

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass
    def reply(self,data,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'")
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        if self.path!='/' or self.headers.get('Host')!=addr:
            return self.send_error(404)
        self.reply(render_page(),'text/html')
    def do_POST(self):
        global last
        if self.headers.get('Host')!=addr or self.headers.get('Origin')!='http://'+addr or self.headers.get('X-Key')!=TOKEN:
            return self.send_error(403)
        last=time.monotonic()
        try:
            req=json.loads(self.rfile.read(min(4096,int(self.headers.get('Content-Length','0')))))
            if req.get('a'):
                start(req['a'],req.get('name',''),req.get('proof',''))
            with guard:
                data=json.dumps(view).encode()
        except Exception as exc:
            data=json.dumps({'failure':str(exc)}).encode()
        self.reply(data,'application/json')

def show(url):
    paths=[Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')]
    if l.WIN:
        paths=[Path(os.environ[k])/s for k in ('ProgramFiles','ProgramFiles(x86)','LOCALAPPDATA') if k in os.environ
               for s in ('Microsoft/Edge/Application/msedge.exe','Google/Chrome/Application/chrome.exe')]
    for p in paths:
        if p.is_file():
            subprocess.Popen([str(p),'--app='+url,'--window-size=825,625'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            return
    webbrowser.open(url)

if __name__=='__main__':
    try:
        load_config()
    except (ValueError,KeyError,OSError,RuntimeError,TypeError,AttributeError):
        update(error=True,msg='Nie udało się odczytać konfiguracji. Podaj adres ponownie.')
    if view['repo']:
        start('refresh','','')
    if '--native' in sys.argv:
        # stdout is reserved for the WebKit bridge, including during Git operations.
        pipe=sys.stdout
        sys.stdout=sys.stderr
        for line in sys.stdin:
            try:
                req=json.loads(line)
                if req.get('a'):
                    start(req['a'],req.get('name',''),req.get('proof',''))
                with guard:
                    response=json.dumps(view)
            except Exception as exc:
                response=json.dumps({'failure':str(exc)})
            print(response,file=pipe,flush=True)
        sys.exit(0)
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    server.timeout=1
    addr='127.0.0.1:'+str(server.server_port)
    show('http://'+addr+'/#'+TOKEN)
    while view['busy'] or time.monotonic()-last<120:
        server.handle_request()
