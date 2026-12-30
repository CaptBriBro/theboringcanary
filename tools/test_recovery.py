import io
import tarfile
from pathlib import Path
import pytest
from recovery import seal,verify,rehearse_media,inspect_media

def bundle(path,entries=None):
    path.mkdir();(path/'database.dump').write_bytes(b'PGDMPfixture-not-a-real-dump')
    with tarfile.open(path/'media.tar.gz','w:gz') as tar:
        for name,data,kind in entries or [('art/test.webp',b'pixels',tarfile.REGTYPE)]:
            info=tarfile.TarInfo(name);info.type=kind;info.size=len(data);info.linkname='outside';tar.addfile(info,io.BytesIO(data))
    return path

def test_roundtrip(tmp_path):
    p=bundle(tmp_path/'backup');seal(p,'0.29');assert verify(p)['media']['media_bytes']==6
    dest=tmp_path/'restored';assert rehearse_media(p,dest)['entries']==1;assert (dest/'art/test.webp').read_bytes()==b'pixels'
    with pytest.raises(FileExistsError):rehearse_media(p,dest)
    with pytest.raises(FileExistsError):seal(p,'0.29')

@pytest.mark.parametrize('name,kind',[('../outside',tarfile.REGTYPE),('/outside',tarfile.REGTYPE),('a\\b',tarfile.REGTYPE),('link',tarfile.SYMTYPE),('link',tarfile.LNKTYPE),('dev',tarfile.CHRTYPE)])
def test_unsafe(tmp_path,name,kind):
    p=bundle(tmp_path/'backup',[(name,b'',kind)])
    with pytest.raises(ValueError):seal(p,'0.29')
    assert not (p/'manifest.json').exists()

@pytest.mark.parametrize('name',['database.dump','media.tar.gz'])
def test_changed(tmp_path,name):
    p=bundle(tmp_path/'backup');seal(p,'0.29');(p/name).write_bytes(b'changed')
    with pytest.raises((ValueError,tarfile.TarError,OSError)):verify(p)

def test_duplicate(tmp_path):
    p=bundle(tmp_path/'backup',[('a',b'1',tarfile.REGTYPE),('a',b'2',tarfile.REGTYPE)])
    with pytest.raises(ValueError):seal(p,'0.29')

def test_bound(tmp_path):
    p=bundle(tmp_path/'backup')
    with pytest.raises(ValueError):inspect_media(p/'media.tar.gz',limit=5)

def test_symlink_dump(tmp_path):
    p=bundle(tmp_path/'backup');(p/'database.dump').rename(tmp_path/'original');(p/'database.dump').symlink_to(tmp_path/'original')
    with pytest.raises(ValueError):seal(p,'0.29')

def test_truncated_gzip(tmp_path):
    p=bundle(tmp_path/'backup');a=p/'media.tar.gz';a.write_bytes(a.read_bytes()[:-4])
    with pytest.raises((EOFError,tarfile.TarError,OSError)):seal(p,'0.29')

def test_conflicting_parent(tmp_path):
    p=bundle(tmp_path/'backup',[('a/b',b'1',tarfile.REGTYPE),('a',b'2',tarfile.REGTYPE)])
    with pytest.raises(ValueError):seal(p,'0.29')

def test_nonobject_manifest(tmp_path):
    p=bundle(tmp_path/'backup');seal(p,'0.29');(p/'manifest.json').write_text('[]')
    with pytest.raises(ValueError):verify(p)

def test_docker_rehearsal_isolated_and_cleaned(tmp_path,monkeypatch):
    import recovery,subprocess
    p=bundle(tmp_path/'backup');seal(p,'0.29');calls=[]
    def run(args,**kw):calls.append(args);return subprocess.CompletedProcess(args,0)
    monkeypatch.setattr(recovery.subprocess,'run',run)
    result=recovery.docker_rehearsal(p);assert result['sessions_and_challenges_cleared']
    launch=calls[0];assert launch[:4]==['docker','--context','default','run'];assert launch[launch.index('--network')+1]=='none'
    assert '-p' not in launch and '--publish' not in launch and '-v' not in launch and '--mount' not in launch
    assert any('pg_restore' in c and '--single-transaction' in c for c in calls)
    assert calls[-1][3:6]==['rm','-f','-v'];assert calls[-1][-1]==launch[launch.index('--name')+1]

def test_docker_cleanup_after_restore_failure(tmp_path,monkeypatch):
    import recovery,subprocess
    p=bundle(tmp_path/'backup');seal(p,'0.29');calls=[]
    def run(args,**kw):
        calls.append(args)
        if 'pg_restore' in args:raise subprocess.CalledProcessError(1,args)
        return subprocess.CompletedProcess(args,0)
    monkeypatch.setattr(recovery.subprocess,'run',run)
    with pytest.raises(subprocess.CalledProcessError):recovery.docker_rehearsal(p)
    assert calls[-1][3:6]==['rm','-f','-v']
