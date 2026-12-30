import base64
import io
import os
import time
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from fastapi import HTTPException
from PIL import Image, PngImagePlugin
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Artwork, ArtworkAsset, ImageStoragePolicy, ImageStorageOverride, Policy, StudioPlacement, User, Order, GenerationJob
from app.storage.objects import LocalStore, S3Store
from app.storage.processing import ImageProcessor
from app.storage.service import MediaService
from app.studio import StudioService

A='0x'+'11'*20; B='0x'+'22'*20

def source(size=(1200,600), fmt='PNG'):
    buf=io.BytesIO(); im=Image.new('RGB',size,'yellow')
    info=PngImagePlugin.PngInfo(); info.add_text('secret','metadata')
    im.save(buf,fmt,**({'pnginfo':info} if fmt=='PNG' else {}))
    return base64.b64encode(buf.getvalue()).decode()

@pytest.fixture
def setup(tmp_path):
    engine=create_engine('sqlite://'); Base.metadata.create_all(engine)
    store=LocalStore(tmp_path/'private')
    with Session(engine,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),ImageStoragePolicy(id=1),User(wallet=A,credits=3),User(wallet=B,credits=3),Order(id='o',owner=A,x=0,y=0,w=100,h=100,amount=1,expires=0,status='paid')]);s.commit()
        yield s,store,MediaService(s,store)
    engine.dispose()

def add(s,media,id='a',owner=A,approved=False,legacy=False):
    a=Artwork(id=id,owner=owner,order_id='o',title='art',caption='',approved=approved,image=source() if legacy else '')
    s.add(a)
    if not legacy: media.persist(a,ImageProcessor.encode(source()))
    s.commit(); return a

def status(code,fn,s):
    with pytest.raises(HTTPException) as e: fn()
    assert e.value.status_code==code;s.rollback()

def test_processing_dimensions_metadata_and_format():
    p=ImageProcessor.encode(source())
    assert (p.width,p.height)==(1024,512)
    for data,size in [(p.full,(1024,512)),(p.thumb,(256,128))]:
        with Image.open(io.BytesIO(data)) as im:
            assert im.format=='WEBP' and im.size==size
            assert 'exif' not in im.info and 'secret' not in im.info
    assert p.size==len(p.full)+len(p.thumb)

@pytest.mark.parametrize('bad',['','not base64!',base64.b64encode(b'<svg></svg>').decode()])
def test_invalid_raster(bad):
    with pytest.raises(Exception): ImageProcessor.encode(bad)

def test_large_dimensions_rejected():
    with pytest.raises(ValueError): ImageProcessor.encode(source((4097,1)))

def test_local_store_rejects_traversal(tmp_path):
    st=LocalStore(tmp_path)
    for key in ['../bad','/tmp/full.webp','a'*32+'/../full.webp']:
        with pytest.raises(ValueError): st.put(key,b'x')

def test_private_public_and_moderator_access(setup):
    s,st,m=setup; a=add(s,m)
    assert a.image=='' and len(list(st.objects()))==2
    status(404,lambda:m.image('a'),s);status(404,lambda:m.image('a',wallet=B),s)
    assert m.image('a',wallet=A).startswith(b'RIFF')
    status(404,lambda:m.image('a',moderator=True),s)
    s.add(StudioPlacement(artwork_id='a',order_id='o',x=0,y=0,w=10,h=10,status='review',created=1));s.commit()
    assert m.image('a',moderator=True).startswith(b'RIFF')
    a.approved=True;s.get(StudioPlacement,'a').status='published';s.commit()
    assert m.image('a','thumb').startswith(b'RIFF');status(404,lambda:m.image('a','bogus'),s)

def test_quota_and_override(setup):
    s,st,m=setup; size=ImageProcessor.encode(source()).size
    p=s.get(ImageStoragePolicy,1);p.wallet_bytes=size;p.total_bytes=size*2;s.commit()
    add(s,m);assert m.usage(A)['used_bytes']==size
    status(413,lambda:add(s,m,'b'),s)
    s.add(ImageStorageOverride(wallet=A,limit_bytes=size*2));s.commit();add(s,m,'b')
    status(413,lambda:add(s,m,'c',B),s)
    assert m.usage()['used_bytes']==size*2 and len(list(st.objects()))==4

def test_migration_preserves_publication_and_reduces_sql_blob(setup):
    s,st,m=setup;a=add(s,m,approved=True,legacy=True);old=len(a.image)
    assert m.usage(A)['legacy_bytes']==old and m.image('a','thumb').startswith(b'RIFF')
    result=m.migrate();assert result=={'migrated':1,'failed_ids':[],'remaining':0}
    s.refresh(a);assert a.image=='' and a.approved and m.usage(A)['legacy_bytes']==0
    assert m.migrate()['migrated']==0

def test_partial_write_preserves_legacy_and_cleanup(setup,monkeypatch):
    s,st,m=setup;a=add(s,m,legacy=True);old=a.image;real=st.put
    def fail(key,data):
        if 'thumb' in key: raise OSError('simulated outage')
        real(key,data)
    monkeypatch.setattr(st,'put',fail)
    result=m.migrate();assert result['failed_ids']==['a'];s.refresh(a);assert a.image==old
    assert s.get(ArtworkAsset,'a') is None
    assert m.cleanup(now=time.time())['deleted_objects']==0
    assert m.cleanup(now=time.time()+100000)['deleted_objects']==1

def test_cleanup_preserves_live_and_removes_deleted(setup):
    s,st,m=setup;add(s,m);add(s,m,'b');obj=s.get(ArtworkAsset,'a').object_id
    m.forget('b');s.delete(s.get(Artwork,'b'));s.commit()
    assert m.cleanup(now=time.time())['deleted_objects']==0
    assert m.cleanup(now=time.time()+100000)['deleted_objects']==2
    assert {x.key.split('/')[0] for x in st.objects()}=={obj}

def test_corrupt_missing_external_never_falls_back(setup):
    s,st,m=setup;add(s,m,approved=True);key=s.get(ArtworkAsset,'a').object_id+'/full.webp';st.delete(key)
    status(503,lambda:m.image('a'),s)

def test_s3_private_prefix_and_bounded_reads():
    client=Mock();st=S3Store('private','canary-test','us-east-1',client=client);key='a'*32+'/full.webp'
    st.put(key,b'webp');call=client.put_object.call_args.kwargs
    assert call['Key']=='canary-test/'+key and 'ACL' not in call and call['CacheControl']=='no-store'
    body=io.BytesIO(b'webp');client.get_object.return_value={'ContentLength':4,'Body':body};assert st.get(key)==b'webp' and body.closed
    body=io.BytesIO(b'oversize');client.get_object.return_value={'ContentLength':100000000,'Body':body}
    with pytest.raises(ValueError):st.get(key)
    assert body.closed

def test_studio_generation_uses_external_storage(setup,monkeypatch):
    s,st,m=setup
    monkeypatch.setattr('app.studio.ImageService',lambda:SimpleNamespace(generate=lambda prompt:source()))
    monkeypatch.setattr('app.storage.service.configured_store',lambda:st)
    service=StudioService(s);b=SimpleNamespace(x=0,y=0,w=20,h=20,title='art',caption='',prompt='bird')
    r=service.generate('o',A,b);aid=r['id'];assert s.get(Artwork,aid).image==''
    assert s.get(User,A).credits==2 and service.list('o',A)['storage']['used_bytes']>0
    service.discard(aid,A);assert s.get(ArtworkAsset,aid) is None and m.usage(A)['used_bytes']==0
    assert s.scalar(select(GenerationJob.status))=='complete'

def test_approval_requires_both_media_objects(setup,monkeypatch):
    s,st,m=setup; a=add(s,m); s.add(StudioPlacement(artwork_id='a',order_id='o',x=0,y=0,w=20,h=20,status='review',created=1));s.commit()
    monkeypatch.setattr('app.storage.service.configured_store',lambda:st)
    key=s.get(ArtworkAsset,'a').object_id+'/thumb.webp';data=st.get(key);st.delete(key)
    status(503,lambda:StudioService(s).approve('a'),s)
    assert not s.get(Artwork,'a').approved
    st.put(key,data);StudioService(s).approve('a');assert s.get(Artwork,'a').approved

def test_audit_reports_orphans_and_missing_assets(setup):
    s,st,m=setup;add(s,m);asset=s.get(ArtworkAsset,'a')
    st.delete(asset.object_id+'/thumb.webp');st.put('f'*32+'/full.webp',b'orphan')
    result=m.audit()
    assert result=={'managed_physical_bytes':asset.full_bytes+6,'orphan_bytes':6,'orphan_objects':1,'missing_objects':1,'size_mismatches':0}
