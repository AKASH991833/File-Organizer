"""Offline file planner. All destinations stay within the selected folder."""
import os,sys,re,stat,hashlib,fnmatch,sqlite3,time,uuid,ctypes
from dataclasses import dataclass
from pathlib import Path
from datetime import datetime
from collections import defaultdict

CATEGORIES={
'Pictures':'jpg jpeg png webp heif heic bmp gif avif raw dng nef cr2 cr3 ico svg tif tiff jxl arw',
'Documents':'pdf doc docx odt rtf txt md xls xlsx xlsm csv tsv ppt pptx odp ods epub mobi pages tex log',
'Videos':'mov mp4 m4v mkv avi webm ts mpg mpeg flv wmv 3gp mts vob ogv',
'Audio':'mp3 wav flac m4a aac opus ogg wma aiff mid midi alac amr',
'Archives':'zip rar 7z tar gz bz2 xz tgz zst cab lzh lzma iso',
'Installers':'exe msi msix msixbundle appx apk deb rpm dmg pkg appimage',
'Design':'psd ai eps fig blend dwg dxf stl fbx obj indd sketch xcf cdr',
'Code':'py js jsx tsx html css scss json xml yaml yml ipynb php java kt cpp h cs sql go rs c rb swift dart vue',
'Fonts':'ttf otf woff woff2 eot',
'Data':'parquet db sqlite sqlite3 accdb sav feather dat ndjson',
'Books':'azw3 azw cbz cbr djvu'}
TYPES={e:c for c,s in CATEGORIES.items() for e in s.split()}
BLOCK=set('tmp temp crdownload download partial part filepart bak bat cmd lnk url vbs ps1 sys dll ini reg desktop'.split())
REVIEW='Duplicate Review'
def size(n):
    for unit in ('B','KB','MB','GB','TB'):
        if n<1024:return f'{n:.0f} {unit}' if unit=='B' else f'{n:.1f} {unit}'
        n/=1024
    return f'{n:.1f} PB'

def safe(name):
    return bool(name and not re.search(r'[<>:"/\\|?*\x00-\x1f]|[. ]$',name) and
                not re.match(r'(?i)^(con|aux|prn|nul|com[0-9]|lpt[0-9])(\.|$)',name) and not name.startswith(('.','~','$')))

def linked(p):
    s=p.lstat()
    return stat.S_ISLNK(s.st_mode) or bool(getattr(s,'st_file_attributes',0)&1024)

def check_root(root):
    p=Path(root).absolute()
    if not p.is_dir() or p==p.parent or str(p).startswith(chr(92)*2) or any(linked(a) for a in (p,*p.parents)):
        raise ValueError('Choose a local folder, not a drive root, shortcut or junction.')
    for key in ('WINDIR','ProgramFiles','ProgramFiles(x86)','ProgramData','LOCALAPPDATA','APPDATA'):
        if os.getenv(key) and p.resolve().is_relative_to(Path(os.environ[key]).resolve()):
            raise ValueError('System and app data folders are excluded.')
    return p

def signature(p):
    s=p.lstat()
    if not stat.S_ISREG(s.st_mode) or s.st_nlink>1 or getattr(s,'st_file_attributes',0)&(1|2|4|1024|4096):
        raise ValueError('Protected, linked or offline item')
    return f'{s.st_dev}:{s.st_ino}:{s.st_size}:{s.st_mtime_ns}'

def digest(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

@dataclass
class Item:
    src:Path
    dst:Path
    category:str
    length:int
    stamp:str
    keep:Path=None
    note:str='Ready'
    ident:int=0

def rules(text):
    result=[]
    for line in text.splitlines():
        if not line.strip():continue
        pat,sep,folder=line.partition('=')
        if not sep or not pat.strip() or not safe(folder.strip()) or len(folder.strip())>70:
            raise ValueError('Use one rule per line, for example Invoice*.pdf=Office')
        result.append((pat.strip().casefold(),folder.strip()))
    return result

def target(root,folder,name,taken):
    d=root/folder
    for parent in (d,*d.parents):
        if parent==root:break
        if os.path.lexists(parent) and (linked(parent) or not parent.is_dir()):raise ValueError('Unsafe destination')
    q=d/name
    n=1
    while str(q).casefold() in taken or os.path.lexists(q):
        n+=1
        q=d/f'{Path(name).stem} ({n}){Path(name).suffix}'
    taken.add(str(q).casefold())
    return q,n>1

def scan(root,mode='Category',custom='',exclude='',prefix='File',age=0):
    root=check_root(root)
    patterns=rules(custom)
    ignores=[x.strip().casefold() for x in exclude.split(';') if x.strip()]
    if mode=='Rename' and not safe(prefix):raise ValueError('Enter a valid prefix')
    out=[]; skipped=[];empty=[];taken=set();groups=defaultdict(list)
    for p in sorted(root.iterdir(),key=lambda f:f.name.casefold()):
        try:
            if not safe(p.name) or linked(p) or any(fnmatch.fnmatchcase(p.name.casefold(),i) for i in ignores):
                skipped.append(p.name);continue
            if p.is_dir():
                if next(p.iterdir(),None) is None:empty.append(p.name)
                continue
            ext=p.suffix[1:].lower()
            if ext in BLOCK or p.resolve()==Path(sys.executable).resolve() or p.name.lower() in ('filepilot.exe','filepilot.py','engine.py'):
                skipped.append(p.name);continue
            sig=signature(p);s=p.stat()
            if age and time.time()-s.st_mtime<age:continue
            cat=next((v for k,v in patterns if fnmatch.fnmatchcase(p.name.casefold(),k)),TYPES.get(ext))
            if mode=='Duplicates':
                if s.st_size:groups[s.st_size].append((p,sig))
                continue
            if not cat:skipped.append(p.name);continue
            date=datetime.fromtimestamp(s.st_mtime)
            folder={'Category':cat,'Extension':ext.upper() or 'No extension','Year / Month':f'{date:%Y/%m}/{cat}',
                    'Size':'Under 10 MB' if s.st_size<10*1024**2 else '10 to 100 MB' if s.st_size<100*1024**2 else '100 MB and up','Rename':''}[mode]
            name=f'{prefix}-{len(out)+1:03d}{p.suffix}' if mode=='Rename' else p.name
            if name==p.name and not folder:continue
            dst,collision=target(root,folder,name,taken)
            out.append(Item(p,dst,cat,s.st_size,sig,note='Renamed safely' if collision else 'Ready'))
        except (OSError,ValueError):skipped.append(p.name)
    for length,items in groups.items():
        if len(items)<2:continue
        known={}
        for p,sig in items:
            try:
                h=digest(p)
                if signature(p)!=sig:raise ValueError('Changed')
                if h not in known:known[h]=p;continue
                dst,_=target(root,REVIEW,p.name,taken)
                out.append(Item(p,dst,REVIEW,length,sig,known[h],'Keep '+known[h].name))
            except (OSError,ValueError):skipped.append(p.name)
    return out,skipped,empty

def exclusive_move(a,b):
    if os.name=='nt':os.rename(a,b)
    elif sys.platform.startswith('linux'):
        rename=ctypes.CDLL(None,use_errno=True).renameat2
        if rename(-100,os.fsencode(a),-100,os.fsencode(b),1):
            n=ctypes.get_errno();raise OSError(n,os.strerror(n))
    else:raise OSError('Unsupported platform')

def validate(root,p):
    if not p.is_absolute() or not p.is_relative_to(root) or not all(safe(n) for n in p.relative_to(root).parts):
        raise ValueError('Invalid path')
    for d in p.parents:
        if d==root:break
        if os.path.lexists(d) and (not d.is_dir() or linked(d)):raise ValueError('Unsafe parent')

class History:
    def __init__(self,file):
        self.db=sqlite3.connect(file)
        self.db.execute('CREATE TABLE IF NOT EXISTS moves(id INTEGER PRIMARY KEY,batch,root,source,dest,stamp,hash,status)')
    def state(self,i,status):
        with self.db:self.db.execute('UPDATE moves SET status=? WHERE id=?',(status,i))
    def history(self,root):
        root=check_root(root);out=[]
        for i,b,a,d,s,h,status in self.db.execute("SELECT id,batch,source,dest,stamp,hash,status FROM moves WHERE root=? AND status IN ('done','pending','restoring') ORDER BY id DESC",(str(root),)):
            a,d=Path(a),Path(d)
            try:
                validate(root,a);validate(root,d)
                if status!='done':
                    if d.exists() and not a.exists() and signature(d)==s and digest(d)==h:self.state(i,'done')
                    elif a.exists() and not d.exists() and signature(a)==s:self.state(i,'cancelled');continue
                    else:raise ValueError('Ambiguous interrupted move. Check both locations.')
                note='Restore'
                if os.path.lexists(a):note='Name occupied'
                elif not d.exists() or signature(d)!=s:note='Changed / missing'
            except (OSError,ValueError):note='Check manually'
            out.append(Item(d,a,b.split('|')[0],int(s.split(':')[2]),s,note=note,ident=i))
        return out
    def apply(self,root,items):
        root=check_root(root);issues=[];done=0
        batch=datetime.now().strftime('%d %b %H:%M:%S')+'|'+uuid.uuid4().hex
        for r in items:
            i=0
            try:
                a,b=r.src,r.dst
                validate(root,a);validate(root,b)
                if signature(a)!=r.stamp or os.path.lexists(b):raise ValueError('Changed source or occupied destination')
                h=digest(a)
                if r.keep:
                    validate(root,r.keep)
                    signature(r.keep)
                    if h!=digest(r.keep):raise ValueError('Original changed')
                if r.ident:
                    record=self.db.execute('SELECT hash FROM moves WHERE id=? AND root=? AND dest=? AND source=? AND status=?',(r.ident,str(root),str(a),str(b),'done')).fetchone()
                    if not record or h!=record[0]:raise ValueError('Restore blocked: changed file or record')
                    i=r.ident;self.state(i,'restoring')
                else:
                    with self.db:
                        i=self.db.execute('INSERT INTO moves(batch,root,source,dest,stamp,hash,status) VALUES(?,?,?,?,?,?,?)',(batch,str(root),str(a),str(b),r.stamp,h,'pending')).lastrowid
                b.parent.mkdir(parents=True,exist_ok=True)
                validate(root,b)
                if signature(a)!=r.stamp:raise ValueError('File changed during check')
                exclusive_move(a,b)
                self.state(i,'restored' if r.ident else 'done');done+=1
            except (OSError,ValueError) as e:
                if i:self.state(i,'done' if r.ident else 'skipped')
                issues.append(f'{r.src.name}: {e}')
        return done,issues
