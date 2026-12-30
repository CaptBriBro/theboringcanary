import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Policy,Message,User
from app.business.service import BusinessService
from app.conversations import ConversationService
A,B,C,D,E=['0x'+str(i)*40 for i in range(1,6)]
@pytest.fixture
def svc():
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e) as s:
        s.add(Policy(id=1));s.add_all([Message(sender=D,recipient=A,envelope='private ciphertext',size=100,created=1),Message(sender=E,recipient=A,envelope='other ciphertext',size=100,created=2)]);s.commit();yield BusinessService(s)
    e.dispose()
def denied(code,fn,*args):
    with pytest.raises(HTTPException) as ex:fn(*args)
    assert ex.value.status_code==code
    # HTTP requests use separate sessions; emulate rollback on error.
    if hasattr(fn,'__self__'):fn.__self__.s.rollback()
def setup(s):
    w=s.create(A,'Studio North')['id'];s.invite(A,w,B,'manager');s.respond(B,w,True);s.invite(A,w,C,'operator');s.respond(C,w,True);return w

def test_invite_requires_acceptance(svc):
    w=svc.create(A,'Studio')['id'];svc.invite(A,w,B.upper().replace('0X','0x'),'operator');assert svc.list(B)[0]['status']=='invited'
    denied(404,svc.tickets,B,w);denied(404,svc.respond,C,w,True)
    svc.respond(B,w,True);assert svc.list(B)[0]['role']=='operator';assert svc.tickets(B,w)==[]
    denied(404,svc.respond,B,w,True)

def test_roles_and_assignment(svc):
    w=setup(svc);t=svc.share(A,w,D);tid=t['id'];assert svc.tickets(C,w)==[]
    denied(403,svc.invite,B,w,E,'operator');denied(403,svc.share,B,w,E);denied(403,svc.assign,C,w,tid,C)
    denied(422,svc.assign,B,w,tid,E);svc.assign(B,w,tid,C);assert svc.tickets(C,w)==[svc.tickets(A,w)[0]]
    denied(403,svc.members,C,w);svc.status(C,w,tid,'closed');denied(403,svc.status,C,w,tid,'open');denied(409,svc.assign,B,w,tid,B)
    svc.status(B,w,tid,'open');svc.assign(B,w,tid,None);assert svc.tickets(C,w)==[]

def test_no_private_mail_access(svc):
    w=setup(svc);t=svc.share(A,w,D);svc.assign(A,w,t['id'],C)
    assert 'envelope' not in svc.tickets(C,w)[0];assert ConversationService(svc.s).messages(C,D)['items']==[]
    assert ConversationService(svc.s).messages(A,D)['items'][0]['envelope']=='private ciphertext'
    denied(404,svc.share,A,w,B)

def test_cross_workspace_and_revoke(svc):
    w=setup(svc);other=svc.create(E,'Other')['id'];t=svc.share(A,w,D);svc.assign(A,w,t['id'],C)
    denied(404,svc.tickets,E,w);denied(404,svc.assign,E,other,t['id'],E)
    svc.revoke(A,w,C);denied(404,svc.tickets,C,w);assert svc.tickets(A,w)[0]['assignee'] is None
    svc.invite(A,w,C,'operator');denied(404,svc.tickets,C,w);svc.respond(C,w,True);assert svc.tickets(C,w)==[]

def test_leave_and_remove(svc):
    w=setup(svc);t=svc.share(A,w,D);assert svc.share(A,w,D)['id']==t['id'];svc.assign(A,w,t['id'],B)
    svc.leave(B,w);assert svc.tickets(A,w)[0]['assignee'] is None;denied(404,svc.members,B,w)
    denied(403,svc.remove,C,w,t['id']);svc.remove(A,w,t['id']);assert svc.tickets(A,w)==[]
    assert ConversationService(svc.s).messages(A,D)['items']

def test_limits_and_decline(svc):
    w=svc.create(A,'Studio')['id'];denied(409,svc.create,A,'Another');svc.MAX_MEMBERS=1;svc.MAX_TICKETS=1
    svc.invite(A,w,B,'operator');denied(429,svc.invite,A,w,C,'operator')
    svc.respond(B,w,False);assert svc.list(B)==[];svc.invite(A,w,C,'operator');svc.respond(C,w,True)
    svc.share(A,w,D);denied(429,svc.share,A,w,E)

def test_migration_from_message_reads(tmp_path):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from app.deploy import migration_config,migrate
    e=create_engine(f'sqlite:///{tmp_path}/upgrade.db')
    with e.begin() as c:
        cfg=migration_config();cfg.attributes['connection']=c;command.upgrade(cfg,'0006_message_reads')
    with Session(e) as s:s.add(User(wallet=A));s.commit()
    migrate(e)
    with e.connect() as c:assert not compare_metadata(MigrationContext.configure(c,opts={'compare_type':True}),Base.metadata)
    with Session(e) as s:assert s.get(User,A)
