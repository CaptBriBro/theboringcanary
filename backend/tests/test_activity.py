import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.db import Base
from app.models import (User, Message, PendingMail, KeyRecord, Order, CreditPurchase,
                        PaymentWatch, GenerationJob, Artwork, StudioPlacement)
from app.experience.service import ActivityService

A='0x'+'11'*20; B='0x'+'22'*20; C='0x'+'33'*20
@pytest.fixture
def db():
    engine=create_engine('sqlite:///:memory:'); Base.metadata.create_all(engine)
    with Session(engine) as s:
        yield s
    engine.dispose()
def summary(s,w=A): return ActivityService(s,lambda:100).summary(w)
def msg(sender,recipient,deleted=False):
    return Message(sender=sender,recipient=recipient,envelope='not returned',size=10,created=1,recipient_deleted=deleted)
def pending(id,sender,recipient,expires=200,box='box'):
    return PendingMail(id=id,sender=sender,recipient=recipient,sender_box=box,size=10,created=1,expires=expires)
def order(id,owner,status,expires=200):
    return Order(id=id,owner=owner,x=0,y=0,w=10,h=10,amount=1,expires=expires,status=status)
def test_empty_summary(db):
    result=summary(db); assert result.pop('as_of')==100 and all(v==0 for v in result.values())
def test_mail_isolation_and_deletion(db):
    db.add_all([msg(B,A),msg(B,A,True),msg(A,B),msg(C,B)]);db.commit()
    assert summary(db)['inbox']==1 and summary(db,B)['inbox']==2
    assert 'not returned' not in str(summary(db))
def test_pending_ready_expired_and_offline(db):
    db.add_all([KeyRecord(wallet=B,public_key='key',signature='sig'),pending('1',A,B),pending('2',A,C),pending('3',A,B,100),pending('4',A,B,box='{"offline":true}'),pending('5',B,A),pending('6',C,A,99)]);db.commit()
    assert summary(db)['ready_outgoing']==1 and summary(db)['pending_incoming']==1
    assert summary(db,B)['pending_incoming']==2 and summary(db,B)['ready_outgoing']==0
    assert 'offline' not in str(summary(db))
def test_payment_counts_are_scoped(db):
    db.add_all([order('a',A,'reserved'),order('b',A,'reserved',100),order('c',A,'paid'),order('d',A,'payment_review'),order('e',B,'paid'),CreditPurchase(id='pack',owner=A,request_key='r',package='starter',credits=10,created=1,status='payment_review'),PaymentWatch(order_id='a',owner=A,tx_hash='x',status='pending',next_attempt=200,created=1,updated=1),PaymentWatch(order_id='e',owner=B,tx_hash='y',status='pending',next_attempt=200,created=1,updated=1)]);db.commit()
    r=summary(db);assert (r['active_reservations'],r['paid_orders'],r['payment_review'],r['payment_pending'])==(1,1,2,1)
    assert summary(db,B)['payment_review']==0 and 'tx_hash' not in r
def test_generation_and_review_counts(db):
    db.add_all([User(wallet=A,credits=7),User(wallet=B,credits=100),GenerationJob(id='j1',owner=A,created=1,status='queued'),GenerationJob(id='j2',owner=A,created=1,status='running'),GenerationJob(id='j3',owner=A,created=1,status='uncertain'),GenerationJob(id='j4',owner=B,created=1,status='queued')]);
    for id,owner,status in [('a',A,'review'),('b',B,'review'),('c',A,'published')]:
        db.add(Artwork(id=id,order_id='o',owner=owner,title='private',caption='private',image='private',approved=status=='published'));db.add(StudioPlacement(artwork_id=id,order_id='o',x=0,y=0,w=10,h=10,status=status,created=1))
    db.commit(); r=summary(db); assert (r['credits'],r['ai_active'],r['ai_uncertain'],r['artwork_review'])==(7,2,1,1)
    assert summary(db,B)['credits']==100 and 'private' not in str(r)

def test_verified_refunds_not_open_review(db):
    from app.models import VerifiedRefund
    db.add_all([order('r',A,'payment_review'),CreditPurchase(id='pack',owner=A,request_key='r',package='starter',credits=10,created=1,status='payment_review')]);db.commit()
    assert summary(db)['payment_review']==2
    db.add_all([VerifiedRefund(payment_id=id,tx_hash='0x'+str(i)*64,block_number=10,block_hash='h',block_time=2,recorded=3,actor=B) for i,id in enumerate(['r','pack'],1)]);db.commit()
    assert summary(db)['payment_review']==0
