"""Build, check, install or restore this exact edition of Go! Go! Nippon!"""
from bgi import BASE,ROOT,arc,rebuild,entries,unpack
import hashlib,json,sys,subprocess,tempfile,os
from pathlib import Path

GAME=ROOT/'sysprg.arc'
ORIGINAL='2D56BEC9BA8FCCC7A51220E0BF04EA18AF9E014D92F34E5E1C8DE425EB7E21AF'
COMPAT={
    'BGI.exe':'2CC889B0E60F5663A0ADC6C1B3BC598AC0ADB3D6B39B7D5EAE6391CADD209C88',
    'sysgrp.arc':'393B263DB9E3439ED31462C1CE86F8B1DFAB3FF370F7C742FE9ECFE6CE470614',
    'data01000.arc':'96C13D7C0517B251690387015BF5D6F08A741C3B3DA4428ED22B945BE27F58BE',
}
BACKUP=BASE/'sysprg.original.bak'
MODE=BASE/'mode.bin'
DB=BASE/'readings.bin'
STATE=BASE/'installed.json'
def digest(data):return hashlib.sha256(data).hexdigest().upper()
def require(ok,msg):
    if not ok:raise RuntimeError(msg)
def write(path,data):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as f:
        tmp=Path(f.name)
        f.write(data)
        f.flush()
        os.fsync(f.fileno())
    try:
        require(digest(tmp.read_bytes())==digest(data),'Staging failed')
        os.replace(tmp,path)
    finally:tmp.unlink(missing_ok=True)
def closed():
    out=subprocess.check_output(['tasklist.exe','/FI','IMAGENAME eq BGI.exe','/FO','CSV','/NH'])
    require(b'bgi.exe' not in out.lower(),'Please close the game first.')
def verify_files(state):
    require(digest(BACKUP.read_bytes())==ORIGINAL,'Invalid original backup')
    require(digest(GAME.read_bytes())==state['modified'],'Installed archive differs')
    require(digest(DB.read_bytes())==state['table'],'Incorrect reading table')
    require(MODE.read_bytes() in (bytes(16),b'\1'+bytes(15)),'Invalid mode file')
    from verify import check
    archive=dict(entries(GAME.read_bytes()))
    scripts={n:unpack(archive[n]) for n in state['scripts']}
    require({n:digest(d) for n,d in scripts.items()}==state['scripts'],'Script verification failed')
    check(scripts,DB.read_bytes())
    print('Installed archive and backup verified. Furigana', 'ON' if MODE.read_bytes()[0] else 'OFF')
def main(action):
    require(__debug__,'Run Python without -O to enable checks.')
    current=GAME.read_bytes()
    state=json.loads(STATE.read_text()) if STATE.exists() else {}
    if action=='restore':
        if digest(current)==ORIGINAL:
            print('Already restored.')
            return
        require(digest(current)==state.get('modified'),'Archive changed since installation. Refusing to overwrite.')
        original=BACKUP.read_bytes()
        require(digest(original)==ORIGINAL,'Invalid backup')
        closed()
        write(GAME,original)
        require(digest(GAME.read_bytes())==ORIGINAL,'Restore verification failed')
        print('Original sysprg.arc restored and verified.')
        return
    for name,h in COMPAT.items():
        require(digest((ROOT/name).read_bytes())==h,'Different game version: '+name)
    if action=='check' or digest(current)==state.get('modified'):
        verify_files(state)
        return
    require(action in ('install','build'),'Expected install, check, restore or build.')
    require(digest(current)==ORIGINAL,'Unsupported or modified archive. No changes made.')
    require(not BACKUP.exists() or digest(BACKUP.read_bytes())==ORIGINAL,'Backup conflict')
    if MODE.exists():require(MODE.read_bytes() in (bytes(16),b'\1'+bytes(15)),'Unexpected mode file')
    if DB.exists():require(digest(DB.read_bytes())==state.get('table'),'Reading table was edited')
    from table import make_table
    from program import menu,dialogue
    from verify import check
    db,high=make_table()
    changes={n+'._bp':dialogue(n,high) for n in ('scrmsg','scrmsgsub','msgwndctrl')}
    changes['cnfgwnd._bp']=menu()
    check(changes,db)
    modified=rebuild(current,changes)
    state=dict(original=ORIGINAL,modified=digest(modified),table=digest(db),
               scripts={name:digest(raw) for name,raw in changes.items()})
    print('Verified archive round trip.',len(changes),'of',len(arc('sysprg')),'entries changed.')
    if action=='build':return
    closed()
    if not BACKUP.exists():write(BACKUP,current)
    require(digest(BACKUP.read_bytes())==ORIGINAL,'Backup verification failed')
    if not MODE.exists():write(MODE,b'\1'+bytes(15))
    write(STATE,json.dumps(state,indent=2).encode())
    write(DB,db)
    require(GAME.read_bytes()==current,'Game files changed during build')
    write(GAME,modified)
    try:verify_files(state)
    except Exception:
        if GAME.read_bytes()==modified:write(GAME,current)
        raise

if __name__=='__main__':main(sys.argv[1] if len(sys.argv)==2 else 'build')
