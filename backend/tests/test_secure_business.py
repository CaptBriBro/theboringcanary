import base64,hashlib,json
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Policy,User,KeyRecord,BusinessMailMessage,MailBlock
from app.business.service import BusinessService
from app.secure_business.service import SecureBusinessService,statement
from app.config import settings
A,B,C,D,E=['0x'+str(i)*40 for i in range(1,6)]
def b64(b):return base64.b64encode(b).decode()
def sign(wallet,msg):return hashlib.sha256((wallet+msg).encode()).hexdigest()
def verify(wallet,msg,sig):return sign(wallet,msg)==sig
@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setattr(settings,'business_mail_experimental',True);monkeypatch.setattr(settings,'environment','development');monkeypatch.setattr(settings,'saas_limits_enabled',False)
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e) as s:
        s.add(Policy(id=1));s.add_all([User(wallet=a) for a in [A,B,C,D,E]])
        for i,a in enumerate([A,B,C,D,E],1):
            k=b64(bytes([i])*32);s.add(KeyRecord(wallet=a,public_key=k,signature=sign(a,f'theboringcanary encryption key v1\n{a}\n{k}')))
        s.commit();team=BusinessService(s);id=team.create(A,'Studio')['id'];team.invite(A,id,B,'operator');team.respond(B,id,True)
        service=SecureBusinessService(s,verify=verify);yield service,team,id
    e.dispose()
def denied(code,fn,*args):
    with pytest.raises(HTTPException) as ex:fn(*args)
    assert ex.value.status_code==code;fn.__self__.s.rollback()
def roster(s,id):
    r=s.draft(A,id);s.publish(A,id,r,sign(A,statement('roster',r)));return r
def envelope(r,sender=C,peer=C,mid='a'*32):
    e={'id':mid,'workspace':r['workspace'],'version':r['version'],'peer':peer,'sender':sender,'ciphertext':b64(b'x'*40),'wraps':{a:b64(b'w'*72) for a in set(r['keys'])|{peer}},'key_hash':'f'*64}
    e['signature']=sign(sender,statement('message',e));return e

def test_scope_and_idempotency(setup):
    s,t,id=setup;r=roster(s,id);e=envelope(r);assert s.send(C,id,e)==s.send(C,id,e)
    for a in [A,B,C]:assert s.messages(a,id)['items'][0]['envelope']==e
    assert s.messages(D,id)['items']==[]
    denied(403,s.send,D,id,envelope(r,D,C,'b'*32))
    assert s.messages(A,id,peer=D)['items']==[]

def test_revocation_and_rejoin(setup):
    s,t,id=setup;r=roster(s,id);s.send(C,id,envelope(r));t.revoke(A,id,B)
    denied(404,s.messages,B,id);denied(409,s.send,C,id,envelope(r,mid='b'*32));r=roster(s,id)
    assert B not in r['keys'];s.send(C,id,envelope(r,mid='b'*32));t.invite(A,id,B,'operator');t.respond(B,id,True);assert s.messages(B,id)['items']==[]
    r=roster(s,id);s.send(C,id,envelope(r,mid='c'*32));assert len(s.messages(B,id)['items'])==1
    assert len(s.messages(A,id)['items'])==3

def test_roster_change_and_owner_signature(setup):
    s,t,id=setup;r=s.draft(A,id);denied(403,s.publish,B,id,r,sign(B,statement('roster',r)));denied(422,s.publish,A,id,r,'bad')
    t.invite(A,id,D,'manager');t.respond(D,id,True);denied(409,s.publish,A,id,r,sign(A,statement('roster',r)))
    r=roster(s,id);assert D in r['keys']

def test_tampering_and_missing_wrap(setup):
    s,t,id=setup;r=roster(s,id);e=envelope(r);e['wraps'].pop(B);denied(422,s.send,C,id,e)
    e=envelope(r);e['ciphertext']=b64(b'y'*40);denied(422,s.send,C,id,e)
    e=envelope(r);e['signature']='bad';denied(422,s.send,C,id,e)

def test_quota_block_and_delete_replay(setup):
    s,t,id=setup;r=roster(s,id);e=envelope(r);s.s.add(MailBlock(owner=A,blocked=C));s.s.commit();denied(409,s.send,C,id,e)
    s.s.delete(s.s.get(MailBlock,(A,C)));s.s.commit();s.send(C,id,e);denied(403,s.purge,B,id,e['id']);s.purge(A,id,e['id']);assert s.messages(C,id)['items']==[];denied(409,s.send,C,id,e)
    s.MAX_BYTES=1;denied(409,s.send,C,id,envelope(r,mid='b'*32))

def test_disabled_and_missing_keys(setup,monkeypatch):
    s,t,id=setup;s.s.delete(s.s.get(KeyRecord,B));s.s.commit();denied(409,s.draft,A,id)
    monkeypatch.setattr(settings,'business_mail_experimental',False);denied(404,s.messages,A,id)

def test_migration_from_saas(tmp_path):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from app.deploy import migration_config,migrate
    e=create_engine(f'sqlite:///{tmp_path}/upgrade.db')
    with e.begin() as c:
        cfg=migration_config();cfg.attributes['connection']=c;command.upgrade(cfg,'0008_saas')
    with Session(e) as s:s.add(User(wallet=A));s.commit()
    migrate(e)
    with e.connect() as c:assert not compare_metadata(MigrationContext.configure(c,opts={'compare_type':True}),Base.metadata)
    with Session(e) as s:assert s.get(User,A)
