import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Message, MessageRead, Contact, Policy
from app.conversations import ConversationService
A='0x'+'11'*20;B='0x'+'22'*20;C='0x'+'33'*20;D='0x'+'44'*20

@pytest.fixture
def mailbox():
    e=create_engine('sqlite://')
    @event.listens_for(e,'connect')
    def fk(c,_):c.execute('PRAGMA foreign_keys=ON')
    Base.metadata.create_all(e)
    with Session(e,expire_on_commit=False) as s:
        s.add(Policy(id=1));s.commit();yield s,ConversationService(s,lambda:1234)
    e.dispose()

def add(s,a,b,**kw):
    m=Message(sender=a,recipient=b,envelope='ciphertext',size=10,created=kw.pop('created',100),**kw);s.add(m);s.commit();return m

def test_group_visibility_and_private_alias(mailbox):
    s,c=mailbox;add(s,A,B);add(s,B,A);add(s,C,A);add(s,B,C);add(s,A,D,sender_deleted=True);add(s,D,A,recipient_deleted=True)
    s.add_all([Contact(owner=A,wallet=B,alias='My alias'),Contact(owner=B,wallet=A,alias='Secret alias')]);s.commit()
    r=c.conversations(A)['items'];assert [x['peer'] for x in r]==[C,B];assert r[1]['alias']=='My alias';assert r[1]['count']==2 and r[1]['unread']==1;assert 'envelope' not in r[1]
    assert c.notifications(A)=={'unread_messages':2,'unread_conversations':2}

def test_private_read_idempotent(mailbox):
    s,c=mailbox;m=add(s,B,A);assert c.messages(A,B)['items'][0]['unread'];assert not c.messages(B,A)['items'][0]['unread']
    for w in [B,C]:
        with pytest.raises(HTTPException) as e:c.mark_read(w,m.id)
        assert e.value.status_code==404;s.rollback()
    assert c.mark_read(A,m.id)==c.mark_read(A,m.id)=={'ok':True};assert s.scalar(select(func.count()).select_from(MessageRead))==1
    assert c.notifications(A)['unread_messages']==0;assert 'read_at' not in c.messages(B,A)['items'][0];assert not c.messages(A,B)['items'][0]['unread']

def test_deleted_copies_and_cascade(mailbox):
    s,c=mailbox;m=add(s,B,A);c.mark_read(A,m.id);m.recipient_deleted=True;s.commit();assert c.messages(A,B)['items']==[];assert c.messages(B,A)['items'];assert c.notifications(A)['unread_messages']==0
    with pytest.raises(HTTPException):c.mark_read(A,m.id)
    s.rollback();s.delete(m);s.commit();assert s.scalar(select(func.count()).select_from(MessageRead))==0
    assert c.notifications(A)['unread_messages']==0

def test_cursor_order_and_bounds(mailbox):
    s,c=mailbox;first=add(s,B,A,created=900);second=add(s,A,B,created=10);third=add(s,B,A,created=30)
    page=c.messages(A,B,2);assert [r['id'] for r in page['items']]==[third.id,second.id];assert c.messages(A,B,2,page['next_before'])['items'][0]['id']==first.id
    assert c.messages(A,C)['items']==[];assert c.conversations(A,1)['next_offset'] is None
    for f in [lambda:c.messages(A,B,51),lambda:c.messages(A,B,before=0),lambda:c.messages(A,'bad'),lambda:c.conversations(A,offset=-1)]:
        with pytest.raises(HTTPException):f()

def test_thread_paging(mailbox):
    s,c=mailbox;add(s,B,A);add(s,C,A);add(s,D,A);add(s,B,A)
    p=c.conversations(A,2);assert [r['peer'] for r in p['items']]==[B,D];assert p['next_offset']==2;assert c.conversations(A,2,p['next_offset'])['items'][0]['peer']==C
    assert c.notifications(A)=={'unread_messages':4,'unread_conversations':3}

@pytest.mark.parametrize('stamp',[True,False])
def test_upgrade_connect(tmp_path,stamp):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from app.deploy import migration_config,migrate
    from sqlalchemy import text
    e=create_engine(f'sqlite:///{tmp_path}/legacy.db')
    with e.begin() as conn:
        cfg=migration_config();cfg.attributes['connection']=conn;command.upgrade(cfg,'0005_connect')
        if not stamp:conn.execute(text('DROP TABLE alembic_version'))
    with Session(e) as s:add(s,B,A)
    migrate(e)
    with e.connect() as conn:assert not compare_metadata(MigrationContext.configure(conn,opts={'compare_type':True}),Base.metadata)
    with Session(e) as s:assert ConversationService(s).notifications(A)['unread_messages']==1
