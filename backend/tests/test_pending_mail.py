import base64
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from app.db import Base
from app.models import User, Policy, PendingMailPolicy, KeyRecord, PendingMail, PendingDelivery, Message, SendEvent
from app.mail_service import MailService
from app.mail_envelopes import EnvelopeCodec
from app.maintenance import MaintenanceService

A='0x'+'11'*20; B='0x'+'22'*20; C='0x'+'33'*20
BOX=base64.b64encode(b'a'*100).decode(); OTHER_BOX=base64.b64encode(b'b'*100).decode()
NOW=int(datetime(2026,12,9,12,tzinfo=timezone.utc).timestamp())

def add_key(s,w):
    s.add(KeyRecord(wallet=w,public_key=base64.b64encode(b'k'*32).decode(),signature='test-only'));s.commit()

def init(engine):
    Base.metadata.create_all(engine)
    with Session(engine) as s:
        s.add_all([Policy(id=1),PendingMailPolicy(id=1),User(wallet=A),User(wallet=C)]);s.commit();add_key(s,A);add_key(s,C)

@pytest.fixture
def setup():
    engine=create_engine('sqlite://');init(engine);clock=[NOW]
    with Session(engine,expire_on_commit=False) as s:
        yield s,MailService(s,lambda:clock[0]),clock
    engine.dispose()

def recipient(s):
    s.add(User(wallet=B));s.commit();add_key(s,B)

def queue(mail):return mail.queue(A,B,BOX)

def assert_http(code,fn,s):
    with pytest.raises(HTTPException) as e:fn()
    assert e.value.status_code==code;s.rollback()

def test_queue_unregistered_and_metadata_only(setup):
    s,m,t=setup;r=queue(m);assert r['status']=='pending';assert s.get(User,B) is None
    assert m.outgoing(A)[0]['sender_box']==BOX
    assert not m.outgoing(A)[0]['ready'];assert m.outgoing(C)==[]
    assert set(m.incoming(B)[0])=={'id','sender','recipient','created','expires'}
    assert m.incoming(C)==[];assert m.usage(B)['storage']==0
    assert m.usage(A)=={'daily':1,'monthly':1,'storage':EnvelopeCodec.reserved_size(BOX),'pending_storage':EnvelopeCodec.reserved_size(BOX)}

def test_release_after_registration_and_retry(setup):
    s,m,t=setup;r=queue(m);before=m.usage(A);recipient(s);assert m.outgoing(A)[0]['ready']
    result=m.release(A,r['id'],OTHER_BOX);assert result['status']=='delivered'
    row=s.get(Message,result['id']);assert row.created==NOW;assert json.loads(row.envelope)=={'v':2,'sender':BOX,'recipient':OTHER_BOX}
    assert m.usage(A)=={**before,'pending_storage':0};assert m.usage(B)['storage']==row.size
    assert m.release(A,r['id'],OTHER_BOX)==result;assert m.outgoing(A)==[];assert m.incoming(B)==[]
    assert s.scalar(select(func.count()).select_from(Message))==1
    assert s.scalar(select(func.count()).select_from(SendEvent))==1

def test_release_requires_sender_and_recipient_key(setup):
    s,m,t=setup;r=queue(m)
    assert_http(404,lambda:m.release(C,r['id'],OTHER_BOX),s)
    assert_http(409,lambda:m.release(A,r['id'],OTHER_BOX),s)
    recipient(s);assert_http(404,lambda:m.release(B,r['id'],OTHER_BOX),s)
    m.release(A,r['id'],OTHER_BOX);assert_http(404,lambda:m.release(C,r['id'],OTHER_BOX),s)

def test_cancel_releases_storage_but_not_quota(setup):
    s,m,t=setup;r=queue(m);assert_http(404,lambda:m.cancel(C,r['id']),s)
    m.cancel(A,r['id']);assert m.usage(A)['storage']==0;assert m.usage(A)['daily']==1
    r=queue(m);m.cancel(B,r['id']);assert m.usage(A)['daily']==2;assert m.outgoing(A)==[]

def test_pair_quota_survives_cancellation(setup):
    s,m,t=setup;s.get(PendingMailPolicy,1).per_pair_daily=1;s.commit()
    r=queue(m);m.cancel(A,r['id']);assert_http(429,lambda:queue(m),s)
    t[0]+=86400;assert queue(m)['status']=='pending'

def test_pending_quota_and_storage(setup):
    s,m,t=setup;s.get(User,A).daily=1;s.commit();queue(m);assert_http(429,lambda:queue(m),s)
    s.get(User,A).daily=20;s.get(User,A).storage=EnvelopeCodec.reserved_size(BOX);s.commit()
    assert_http(409,lambda:queue(m),s)

def test_incoming_cap_prevents_global_flood(setup):
    s,m,t=setup;s.get(PendingMailPolicy,1).max_incoming=1;s.commit();queue(m)
    assert_http(429,lambda:m.queue(C,B,BOX),s)

def test_outgoing_cap(setup):
    s,m,t=setup;s.get(PendingMailPolicy,1).max_outgoing=1;s.commit();queue(m)
    assert_http(429,lambda:m.queue(A,'0x'+'44'*20,BOX),s)

def test_full_recipient_stays_pending(setup):
    s,m,t=setup;r=queue(m);recipient(s);s.get(User,B).storage=1;s.commit()
    assert_http(409,lambda:m.release(A,r['id'],OTHER_BOX),s);assert m.outgoing(A)[0]['ready']
    s.get(User,B).storage=100000;s.commit();assert m.release(A,r['id'],OTHER_BOX)['status']=='delivered'

def test_release_preserves_reservation_after_sender_quota_reduction(setup):
    s,m,t=setup;r=queue(m);recipient(s);s.get(User,A).storage=0;s.get(User,A).daily=0;s.commit()
    assert m.release(A,r['id'],OTHER_BOX)['status']=='delivered'

def test_expiry_and_cleanup(setup):
    s,m,t=setup;r=queue(m);t[0]=r['expires'];assert m.outgoing(A)==[];assert m.incoming(B)==[];assert m.usage(A)['storage']==0
    recipient(s);assert_http(410,lambda:m.release(A,r['id'],OTHER_BOX),s)
    assert MaintenanceService(s).cleanup(t[0])['expired_pending_mail']==1;assert s.get(PendingMail,r['id']) is None

def test_block_clears_pending_and_prevents_delivery(setup):
    s,m,t=setup;r=queue(m);recipient(s);m.block(B,A);assert m.outgoing(A)==[];assert_http(404,lambda:m.release(A,r['id'],OTHER_BOX),s)
    env=EnvelopeCodec.compose(BOX,OTHER_BOX);assert_http(409,lambda:m.send(A,B,env),s)
    m.unblock(B,A);assert m.send(A,B,env)['status']=='delivered'

def test_disabled_policy_only_blocks_new_queue(setup):
    s,m,t=setup;r=queue(m);s.get(PendingMailPolicy,1).enabled=False;s.commit();assert_http(409,lambda:queue(m),s)
    recipient(s);assert m.release(A,r['id'],OTHER_BOX)['status']=='delivered'

def test_no_queued_when_key_available(setup):
    s,m,t=setup;recipient(s);assert_http(409,lambda:queue(m),s)
    assert m.send(A,B,EnvelopeCodec.compose(BOX,OTHER_BOX))['status']=='delivered'

def test_wrong_box_sizes_and_plaintext(setup):
    s,m,t=setup;assert_http(422,lambda:m.queue(A,B,'plaintext'),s)
    r=queue(m);recipient(s);assert_http(422,lambda:m.release(A,r['id'],base64.b64encode(b'c'*101).decode()),s)
    assert m.outgoing(A)[0]['id']==r['id']

@pytest.mark.parametrize('bad',[None,42,[],{},'not base64',base64.b64encode(b'x'*39).decode(),base64.b64encode(b'x'*4401).decode()])
def test_invalid_box(bad):
    with pytest.raises(HTTPException):EnvelopeCodec.box(bad)

def test_legacy_and_v2_codec():
    old=json.dumps({'sender':BOX,'recipient':OTHER_BOX});assert 'v' not in json.loads(EnvelopeCodec.normalize(old))
    new=EnvelopeCodec.compose(BOX,OTHER_BOX);assert EnvelopeCodec.normalize(new)==new
    with pytest.raises(HTTPException):EnvelopeCodec.normalize(json.dumps({'v':3,'sender':BOX,'recipient':OTHER_BOX}))

def test_concurrent_release_is_idempotent(tmp_path):
    engine=create_engine('sqlite:///'+str(tmp_path/'mail.db'),connect_args={'timeout':10});init(engine)
    with Session(engine,expire_on_commit=False) as s:
        m=MailService(s,lambda:NOW);r=queue(m);recipient(s)
    def release():
        with Session(engine,expire_on_commit=False) as s:return MailService(s,lambda:NOW).release(A,r['id'],OTHER_BOX)
    with ThreadPoolExecutor(max_workers=2) as pool:
        a,b=[f.result() for f in [pool.submit(release),pool.submit(release)]]
    assert a==b
    with Session(engine) as s:
        assert s.scalar(select(func.count()).select_from(Message))==1
        assert s.scalar(select(func.count()).select_from(PendingDelivery))==1
        assert s.scalar(select(func.count()).select_from(SendEvent))==1
    engine.dispose()
