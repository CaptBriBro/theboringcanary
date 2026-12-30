#!/usr/bin/env python3
"""Verify a trusted local-media backup; rehearse recovery without touching live data."""
import argparse
import gzip
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import secrets
import shutil
import subprocess
import tarfile
import tempfile
import time
from datetime import datetime, timezone

ROOT=Path(__file__).resolve().parents[1]
FILES=('database.dump','media.tar.gz')
MAX_BYTES=20*1024**3
MAX_MEMBERS=100_000

def checksum(path):
    h=hashlib.sha256()
    if path.is_symlink() or not path.is_file(): raise ValueError('Backup member must be a regular file')
    with path.open('rb') as f:
        for chunk in iter(lambda:f.read(1024**2),b''): h.update(chunk)
    return {'size':path.stat().st_size,'sha256':h.hexdigest()}

def media_members(archive, limit=MAX_BYTES):
    seen=set(); files=set(); parents=set(); size=0; count=0
    for member in archive:
        count+=1
        if count>MAX_MEMBERS: raise ValueError('Too many media entries')
        name=member.name
        p=PurePosixPath(name)
        if p.is_absolute() or '..' in p.parts or '\\' in name or any(ord(c)<32 for c in name): raise ValueError('Unsafe media path')
        if not (member.isdir() or member.isfile()) or getattr(member,'sparse',None): raise ValueError('Unsupported media entry')
        if not p.parts:
            if not member.isdir(): raise ValueError('Invalid media root')
            continue
        key=p.as_posix()
        if key in seen or any(parent.as_posix() in files for parent in p.parents): raise ValueError('Conflicting media entry')
        if member.isfile():
            if key in parents: raise ValueError('Conflicting media entry')
            files.add(key);size+=member.size
            if size>limit: raise ValueError('Media expansion exceeds configured bound')
        seen.add(key);parents.update(parent.as_posix() for parent in p.parents)
        yield member,p

def inspect_media(path, destination=None, limit=MAX_BYTES):
    count=0;size=0
    with gzip.open(path,'rb') as stream, tarfile.open(fileobj=stream,mode='r|') as archive:
        for member,p in media_members(archive,limit):
            count+=1
            if member.isdir():
                if destination: (destination/p).mkdir(parents=True,exist_ok=True,mode=0o700)
                continue
            size+=member.size
            with archive.extractfile(member) as source:
                if destination:
                    target=destination/p;target.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
                    with os.fdopen(os.open(target,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'wb') as out: shutil.copyfileobj(source,out,1024**2)
                else:
                    while source.read(1024**2): pass
        # Read through the gzip footer to detect CRC/truncation even after the tar end marker.
        trailing=0
        while chunk:=stream.read(1024**2):
            trailing+=len(chunk)
            if trailing>64*1024**2 or any(chunk):raise ValueError('Unexpected data after tar archive')
    return {'entries':count,'media_bytes':size}

def inspect_files(directory):
    if directory.is_symlink() or not directory.is_dir(): raise ValueError('Invalid backup directory')
    records={name:checksum(directory/name) for name in FILES}
    with (directory/'database.dump').open('rb') as f:
        if f.read(5)!=b'PGDMP' or records['database.dump']['size']<=5: raise ValueError('Not a PostgreSQL custom dump')
    return records,inspect_media(directory/'media.tar.gz')

def seal(directory,version):
    records,media=inspect_files(directory)
    report={'format':1,'version':version,'created_utc':datetime.now(timezone.utc).isoformat(),'files':records,'media':media}
    with os.fdopen(os.open(directory/'manifest.json',os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600),'w') as f: json.dump(report,f,indent=2);f.write('\n')
    return report

def verify(directory):
    manifest=directory/'manifest.json'
    if manifest.is_symlink() or not manifest.is_file() or manifest.stat().st_size>16384: raise ValueError('Missing or invalid manifest')
    data=json.loads(manifest.read_text()); records,media=inspect_files(directory)
    if not isinstance(data,dict) or data.get('format')!=1 or data.get('files')!=records or data.get('media')!=media: raise ValueError('Backup manifest mismatch')
    return data

def rehearse_media(directory,destination):
    verify(directory)
    destination.mkdir(mode=0o700,parents=False,exist_ok=False)
    try: return inspect_media(directory/'media.tar.gz',destination)
    except BaseException:
        shutil.rmtree(destination);raise

def docker_rehearsal(directory):
    # Only use a fresh, random, network-disabled disposable container. Never a live Compose DB.
    verify(directory)
    name='canary-rehearsal-'+secrets.token_hex(8)
    env={k:v for k,v in os.environ.items() if k in ('PATH','HOME','USERPROFILE','SYSTEMROOT','WINDIR','DOCKER_CONFIG','XDG_RUNTIME_DIR')}
    base=['docker','--context','default']
    def run(*args,**kwargs): return subprocess.run(base+list(args),env=env,check=True,timeout=300,**kwargs)
    created=False
    try:
        run('run','--detach','--name',name,'--network','none','--env','POSTGRES_PASSWORD='+secrets.token_hex(32),'--env','POSTGRES_DB=canary','postgres:17-alpine',stdout=subprocess.DEVNULL)
        created=True
        for _ in range(40):
            ready=subprocess.run(base+['exec',name,'pg_isready','-h','127.0.0.1','-U','postgres','-d','canary'],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=5)
            if ready.returncode==0:break
            time.sleep(1)
        else: raise RuntimeError('Disposable database not ready')
        with (directory/'database.dump').open('rb') as f:
            run('exec','-i',name,'pg_restore','-U','postgres','-d','canary','--no-owner','--no-privileges','--single-transaction','--exit-on-error',stdin=f,stdout=subprocess.DEVNULL)
        sql="BEGIN; DELETE FROM public.sessions; DELETE FROM public.challenges; COMMIT; SELECT version_num FROM public.alembic_version;"
        run('exec',name,'psql','-X','-v','ON_ERROR_STOP=1','-U','postgres','-d','canary','-c',sql,stdout=subprocess.DEVNULL)
        with tempfile.TemporaryDirectory(prefix='canary-media-rehearsal-') as tmp:
            media=rehearse_media(directory,Path(tmp)/'media')
        return {'database_restore':'passed','sessions_and_challenges_cleared':True,'media':media,'production_approved':False}
    finally:
        if created: run('rm','-f','-v',name,stdout=subprocess.DEVNULL)

def main():
    p=argparse.ArgumentParser(description=__doc__);sub=p.add_subparsers(dest='command',required=True)
    for name in ('seal','verify','rehearse-media','rehearse-db'):
        child=sub.add_parser(name);child.add_argument('backup',type=Path)
        if name=='rehearse-media':child.add_argument('destination',type=Path)
        if name=='rehearse-db':child.add_argument('--trusted-backup',action='store_true',required=True,help='Only restore archives from your own trusted system')
    a=p.parse_args()
    try:
        if a.command=='seal':result=seal(a.backup,(ROOT/'VERSION').read_text().strip())
        elif a.command=='verify':result=verify(a.backup)
        elif a.command=='rehearse-media':result=rehearse_media(a.backup,a.destination)
        else:result=docker_rehearsal(a.backup)
    except (OSError,EOFError,ValueError,RuntimeError,tarfile.TarError,subprocess.SubprocessError) as e:
        p.exit(2,'Recovery failed: '+type(e).__name__+'\n')
    print(json.dumps(result,indent=2))
if __name__=='__main__':main()
