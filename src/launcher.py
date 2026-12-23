"""Przystań — synchronizacja światów Valheim, Python 3.9+."""
import csv, hashlib, io, json, os, re, shutil, struct, subprocess, sys, tarfile, tempfile, time, uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

WIN = sys.platform == 'win32'
NAME = REPO = URL = REF = ''
BASE = (Path(os.environ['LOCALAPPDATA']).parent/'LocalLow' if WIN else Path.home()/'Library/Application Support')
WORLD = BASE/'IronGate/Valheim/worlds_local'/NAME
HOME = BASE/'ValheimSync'/NAME
MAIN = re.compile(r'_main\.(\d+)\.(db2|fwl2|chunks|ok)')
PART = re.compile(r'[0-9a-f]{2}_[0-9a-f]{2}__\d+_\d+\.chunk')

def check(ok, msg):
    if not ok:
        raise RuntimeError(msg)

def read_world(folder):
    files = {}
    for p in folder.iterdir():
        if p.name in ('.DS_Store','desktop.ini','Thumbs.db') or p.name.startswith('cacheMinimap'):
            continue
        check(not p.is_symlink() and p.is_file() and (MAIN.fullmatch(p.name) or PART.fullmatch(p.name)),
              'Nieznany plik w świecie: '+p.name+' — sprawdź format gry.')
        files[p.name] = p.read_bytes()
    return files

def verify(files):
    # Układ indeksu Valheim, wersja 42. Nie zgaduj nowego formatu.
    nums = {m[1] for n in files if (m:=MAIN.fullmatch(n))}
    check(len(nums)==1,'Brak jednej kompletnej wersji zapisu. Sprawdź lokalne kopie.')
    n = nums.pop()
    base = '_main.'+n+'.'
    meta, db, index, ok = [files.get(base+k,b'') for k in ('fwl2','db2','chunks','ok')]
    check(len(ok)==4 and db and len(meta)>32 and int.from_bytes(meta[:4],'little')==len(meta)-4
          and meta[8:9+len(NAME.encode())]==bytes([len(NAME.encode())])+NAME.encode(), 'Niepełny zapis lub inna nazwa świata.')
    check(len(index)>=10 and index[:2]==b'\x2a\x00' and meta[4:8]==b'\x2a\0\0\0',
          'Zmieniony format zapisu. Zachowaj kopię i zaktualizuj launcher.')
    count = int.from_bytes(index[6:10],'little')
    check(0<count and len(index)==10+11*count, 'Nieprawidłowy indeks fragmentów.')
    expected = {f'{y:02x}_{x:02x}__{i}_{j}.chunk' for x,y,i,j,_ in struct.iter_unpack('<BBBiI',index[10:])}
    check(len(expected)==count and all(files.get(p) for p in expected)
          and all(MAIN.fullmatch(p) or PART.fullmatch(p) for p in files),
          'Brakuje fragmentów świata lub zmienił się format.')
    return n

def digest(files):
    h = hashlib.sha256()
    for k,v in sorted(files.items()):
        h.update(k.encode()+b'\0'+hashlib.sha256(v).digest())
    return h.hexdigest()

def local():
    check(not WORLD.is_symlink(),'Folder świata jest dowiązaniem.')
    return read_world(WORLD) if WORLD.exists() else {}

def run(*args, cwd=None, data=None, timeout=180):
    r = subprocess.run(args,cwd=cwd,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                       creationflags=subprocess.CREATE_NO_WINDOW if WIN else 0,timeout=timeout,env=dict(os.environ,GIT_TERMINAL_PROMPT='0',GH_PROMPT_DISABLED='1'))
    if r.returncode:
        raise RuntimeError(r.stderr.decode(errors='replace').strip() or 'Błąd polecenia '+args[0])
    return r.stdout

def git(*args,data=None):
    return run('git','-c','credential.helper=','-c','credential.helper=!gh auth git-credential',
               '-c','core.autocrlf=false','-c','user.name=ValheimSync',
               '-c','user.email=valheim@users.noreply.github.com',*args,cwd=HOME/'git',data=data)

def setup():
    (HOME/'git').mkdir(exist_ok=True, parents=True)
    if not (HOME/'git/.git').exists():
        git('init','-q')

def identity():
    check(REPO, 'Najpierw połącz repozytorium zapisów.')
    info=json.loads(run('gh','api','--hostname','github.com','repos/'+REPO))
    check(info['private'] and info['permissions']['push'] and info['full_name'].lower()==REPO.lower(),
          'Repo musi być prywatne i musisz mieć prawo zapisu.')
    return run('gh','api','--hostname','github.com','user','--jq','.login').decode().strip()

def commit(parent, files, lock, message):
    verify(files)
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        for name,content in files.items():
            (Path(tmp)/name).write_bytes(content)
        (Path(tmp)/'session.json').write_text(json.dumps(lock),encoding='utf8')
        (Path(tmp)/'.gitattributes').write_text('* -text -filter -ident\n')
        git('read-tree','--empty')
        git('--work-tree='+str(tmp),'add','-f','-A','--','.')
        tree=git('write-tree').decode().strip()
    return git('commit-tree',tree,*(['-p',parent] if parent else []),'-m',message).decode().strip()

def push(sha):
    # Każda zmiana ma dokładnie jednego rodzica. Wyścig odrzuci serwer.
    git('push',URL,sha+':'+REF)

def fetch():
    git('fetch','--quiet','--no-tags',URL,'+'+REF+':refs/remotes/sync/current')
    head=git('rev-parse','FETCH_HEAD').decode().strip()
    lock=json.loads(git('show',head+':session.json'))
    return head,lock

def download(head):
    files={}
    with tarfile.open(fileobj=io.BytesIO(git('archive','--format=tar',head)),mode='r:') as ar:
        for f in ar:
            if f.name in ('session.json','.gitattributes'):
                continue
            check(f.isfile() and (MAIN.fullmatch(f.name) or PART.fullmatch(f.name)), 'Nieznany plik z repo.')
            files[f.name]=ar.extractfile(f).read()
    verify(files)
    return files

def save_state(**state):
    tmp=HOME/'state.tmp'
    tmp.write_text(json.dumps(state),encoding='utf8')
    tmp.replace(HOME/'state.json')

def state():
    p=HOME/'state.json'
    return json.loads(p.read_text(encoding='utf8')) if p.exists() else {}

def stamp():
    return datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M UTC')

def running():
    if WIN:
        lines=run('tasklist','/FO','CSV','/NH').decode(errors='replace').splitlines()
        check(lines,'Nie udało się sprawdzić procesów.')
        return any(row and row[0].lower()=='valheim.exe' for row in csv.reader(lines))
    lines=run('ps','-A','-o','comm=').decode(errors='replace').splitlines()
    check(lines,'Nie udało się sprawdzić procesów.')
    return any(Path(s.strip()).name.lower()=='valheim' for s in lines)

def closed():
    check(not running(),'Najpierw całkowicie zamknij Valheim.')

def install(files, previous):
    verify(files)
    if digest(files)==previous:
        return
    WORLD.parent.mkdir(parents=True,exist_ok=True)
    backups=HOME/'backups'
    backups.mkdir(exist_ok=True)
    backup=backups/(time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6])
    with tempfile.TemporaryDirectory(dir=HOME) as tmp:
        staged=Path(tmp)/NAME
        staged.mkdir()
        for name,data in files.items():
            (staged/name).write_bytes(data)
        check(read_world(staged)==files,'Błąd zapisu na dysk.')
        closed()
        check(digest(local())==previous,'Świat zmienił się podczas pobierania.')
        if WORLD.exists():
            WORLD.rename(backup)
            print('Kopia poprzedniego świata:',backup)
        try:
            staged.rename(WORLD)
        except Exception:
            if backup.exists() and not WORLD.exists():
                backup.rename(WORLD)
            raise

def acquire(user,approve=None):
    closed()
    head,lock=fetch()
    check(not lock,'Świat zajęty: '+str(lock.get('user'))+'. Wybierz Dołącz.')
    files=download(head)
    current=local()
    before=digest(current)
    if current and before not in (digest(files),state().get('baseline')):
        print('Lokalny świat różni się od GitHuba. Zostanie przeniesiony do kopii zapasowych.')
        if approve is not None:
            approve(before,head)
        else:
            check(input('Aby grać na wersji z GitHuba, wpisz KOPIA: ').strip()=='KOPIA','Anulowano.')
    lock={'user':user,'id':uuid.uuid4().hex,'since':stamp()}
    sha=commit(head,files,lock,'Host: '+user+' • '+stamp())
    save_state(head=sha,ready=False,baseline=before)
    push(sha)
    install(files,before)
    save_state(head=sha,ready=True,baseline=digest(files))
    return sha

def finish(sha,user):
    closed()
    head,lock=fetch()
    check(head==sha and lock and state().get('head')==sha and state().get('ready'),
          'Sesja zmieniła się. Zachowano lokalny świat, nic nie wysłano.')
    files=local()
    n=verify(files)
    time.sleep(1)
    closed()
    check(files==local(),'Zapis wciąż się zmienia. Ponów zakończenie sesji.')
    old=download(head)
    check(int(n)>=int(verify(old)),'Lokalna wersja jest starsza. Wysyłanie zatrzymane.')
    sha2=commit(head,files,{},f'{user} • zapis #{n} • '+stamp())
    push(sha2)
    save_state(baseline=digest(files))
    print('Zapis #'+n+' na GitHubie. Świat jest wolny.')

def launch():
    uri='steam://rungameid/892970'
    if WIN:
        os.startfile(uri)
    else:
        run('open',uri)

def play(sha,user,report=print):
    closed()
    report('Wybierz '+NAME+'. Do wspólnej gry zaznacz Start Server i ustaw hasło.')
    print('Zostaw to okno otwarte. Po całkowitym wyjściu z gry poczekaj na potwierdzenie.')
    launch()
    for _ in range(150):
        time.sleep(2)
        if running():
            break
    else:
        raise RuntimeError('Nie wykryto gry. Wybierz odzyskiwanie sesji (opcja 3 w terminalu).')
    report('Gra działa. Po zamknięciu Valheima wyślę świat '+NAME+' na GitHub.')
    while running():
        time.sleep(3)
    time.sleep(4)
    report('Sprawdzam i wysyłam zapis…')
    finish(sha,user)

def recover(user):
    head,lock=fetch()
    if not lock:
        if state().get('head') and digest(local())==digest(download(head)):
            save_state(baseline=digest(local()))
        print('Świat jest wolny.')
        return
    print('Host:',lock['user'],lock['since'])
    own=state().get('head')==head
    if own and state().get('ready'):
        if input('Wysłać lokalny zapis i zakończyć sesję? [t/N] ').lower()=='t':
            finish(head,user)
            return
    print('Awaryjne odblokowanie pozostawi na GitHubie stan sprzed sesji.')
    print('Użyj tylko po potwierdzeniu z hostem, że już nie gra i nie ma zmian do wysłania.')
    if input('Wpisz ODBLOKUJ lub naciśnij Enter, aby wrócić: ')=='ODBLOKUJ':
        closed()
        push(commit(head,download(head),{},'Awaryjne odblokowanie: '+user+' • '+stamp()))
        if own:
            save_state()
        print('Odblokowano bez wysyłania zmian.')

@contextmanager
def mutex():
    with (HOME/'launcher.lock').open('a+b') as f:
        f.seek(0)
        if WIN:
            import msvcrt
            msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        else:
            import fcntl
            fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        yield

if __name__=='__main__':
    # Keep a single instance of the engine for the terminal and the panel.
    sys.modules['launcher']=sys.modules[__name__]
    import panel
    try:
        panel.console()
    except (Exception,KeyboardInterrupt) as exc:
        print('Przerwano:',exc or 'anulowano')
        print('Po przerwaniu hostowania zamknij grę i odzyskaj sesję w opcji 3.')
        sys.exit(1)
