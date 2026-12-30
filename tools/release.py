"""Publish only curated files to a new local destination. Never read a vault."""
from __future__ import annotations
import os
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import argparse
import hashlib
import re
import shutil
import stat

ROOT = Path(__file__).resolve().parents[1]
STAGE = Path(os.environ.get("ECHO_PILOT_BUILD", r"F:\AI\tmp\echopilot2")) / 'EchoPilot'
ASSETS = ('art', 'capture', 'data', 'engine', 'examples', 'licenses', 'model', 'ui')
DOCS = ('VERSION', '使用说明.txt', 'README.md', 'NOTICE.md', 'IMPORTS.md')
EXE = ('EchoPilot.exe', 'Microsoft.Web.WebView2.Core.dll', 'Microsoft.Web.WebView2.WinForms.dll', 'WebView2Loader.dll')
SRC = ('backend', 'core', 'imports', 'loadout', 'plans', 'rating', 'reader', 'session', 'vault', 'window_io',
       'test_anna', 'test_backend', 'test_imports', 'test_session', 'test_window_flow', 'test_window_native')
SHOTS = ('overview','lookup','team','practice','score','smallScore','import','library','groups','pick','fit','faces','automation')
EXCLUDE = {'.git','.venv','__pycache__','user','diagnostics','node_modules','target','build','dist','exports',
           'test-error.txt','thumbs.db','desktop.ini','.ds_store'}
BLOCK = {'.tmp','.pyc','.pyo','.bak','.jsonl','.log','.db','.key','.pfx','.pem','.env'}

def digest(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def verify_regular(path):
    if getattr(path.lstat(), 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
        raise ValueError(f'No links in release inputs: {path}')
    if path.is_symlink():
        raise ValueError(f'Symlink in release inputs: {path}')

def walk(path):
    verify_regular(path)
    if path.name.lower() in EXCLUDE or path.suffix.lower() in BLOCK:
        return
    if path.is_dir():
        for child in sorted(path.iterdir()):
            yield from walk(child)
    elif path.is_file():
        yield path
    else:
        raise ValueError(f'Unexpected file type: {path}')

def collect(base, folders, files):
    result={}
    for key in (*folders,*files):
        paths=list(walk(base/key))
        if not paths: raise ValueError('Empty release input: '+key)
        for path in paths:
            rel=path.relative_to(base).as_posix()
            if rel in result: raise ValueError('Duplicate file: '+rel)
            result[rel]=path
    return result

def archive(dest, group, entries):
    with ZipFile(dest,'x',compression=ZIP_DEFLATED,compresslevel=7) as z:
        for rel,path in sorted(entries.items()):
            z.write(path,group+'/'+rel)
    # Check both the ZIP CRCs and the content against the actual files.
    with ZipFile(dest) as z:
        bad=z.testzip()
        if bad: raise ValueError('Failed ZIP test: '+bad)
        if sorted(z.namelist())!=sorted(group+'/'+rel for rel in entries):
            raise ValueError('Unexpected files in the archive')
        for rel,path in entries.items():
            with z.open(group+'/'+rel) as f:
                if hashlib.file_digest(f,'sha256').hexdigest()!=digest(path):
                    raise ValueError('Archive mismatch: '+rel)
    print(f'{dest.name}: {len(entries)} files, {dest.stat().st_size/2**20:.2f} MiB, CRC and SHA-256 OK',flush=True)

def checksums(path,entries):
    with path.open('x',encoding='utf8',newline='\n') as f:
        for rel,p in sorted(entries.items()):
            f.write(digest(p)+'  '+rel+'\n')

def publish(stage, dest, shots):
    stage=stage.resolve(strict=True)
    dest=dest.resolve()
    if dest.drive.upper() in ('', 'C:') or dest in [ROOT,stage] or dest.is_relative_to(ROOT) or dest.is_relative_to(stage):
        raise ValueError('Choose an empty non-system drive folder outside both source and build.')
    if dest.exists() and any(dest.iterdir()):
        raise ValueError('Destination is not empty. No files overwritten.')
    version=(ROOT/'VERSION').read_text(encoding='utf-8-sig').strip()
    if not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',version):
        raise ValueError('Invalid version')
    portable=collect(stage,(*ASSETS,'lib'),(*DOCS,*EXE))
    source=collect(ROOT,(*ASSETS,'native','tools'),(*DOCS,'requirements.txt',*(n+'.py' for n in SRC)))
    shared={rel for rel in source if rel.startswith(tuple(n+'/' for n in ASSETS)) or rel in DOCS}
    if shared!=set(k for k in portable if k not in EXE and not k.startswith('lib/')):
        raise ValueError('Rebuild: stage and source manifests differ')
    for name in shared:
        if digest(source[name])!=digest(portable[name]):
            raise ValueError('Rebuild: stale packaged asset '+name)
    for name in ('lib/EchoCore.exe','lib/_internal/python3.dll','engine/echo-solver.exe','ui/index.html'):
        if name not in portable: raise ValueError('Missing runtime: '+name)
    dest.mkdir(parents=True,exist_ok=True)
    app=dest/'EchoPilot'
    files={}
    for rel,src in portable.items():
        dst=app/rel
        dst.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(src,dst)
        if digest(src)!=digest(dst):raise ValueError('Copy mismatch: '+rel)
        files[rel]=dst
    name='EchoPilot-'+version
    binary=dest/(name+'-win-x64.zip')
    code=dest/(name+'-source.zip')
    archive(binary,'EchoPilot',files)
    archive(code,'echo-pilot-v2',source)
    manifest=dest/'EchoPilot-files.sha256'
    checksums(manifest,{'EchoPilot/'+r:p for r,p in files.items()})
    publishfiles={p.name:p for p in (binary,code,manifest,app/'EchoPilot.exe')}
    publishfiles['EchoPilot/EchoPilot.exe']=publishfiles.pop('EchoPilot.exe')
    if shots:
        preview=dest/'preview'
        preview.mkdir()
        for key in SHOTS:
            pic=stage/'diagnostics'/(key+'.png')
            verify_regular(pic)
            if not pic.is_file(): raise ValueError('Run UI checks before requesting previews.')
            destpic=preview/pic.name
            shutil.copy2(pic,destpic)
            publishfiles['preview/'+pic.name]=destpic
    checksums(dest/'SHA256SUMS.txt',publishfiles)
    print(f'Installed size: {sum(p.stat().st_size for p in files.values())/2**20:.2f} MiB')
    print(dest)

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('output',type=Path,help='new empty output folder on a data drive')
    parser.add_argument('--stage',type=Path,default=STAGE)
    parser.add_argument('--previews',action='store_true',help='include screenshots from the isolated UI checks')
    args=parser.parse_args()
    publish(args.stage,args.output,args.previews)
