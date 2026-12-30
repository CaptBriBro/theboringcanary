import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select, func
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Policy, User, Cell, Order, PaymentEvidence, PaymentIntent
from app.checkout import CheckoutService
from app.payments import Terms, VerifiedPayment, ReceiptValidator, TRANSFER_TOPIC, address_topic
from app.config import settings

OWNER='0x'+'11'*20; TOKEN='0x'+'22'*20; TREASURY='0x'+'33'*20; OTHER='0x'+'44'*20
HASH='0x'+'aa'*32; BLOCK='0x'+'bb'*32

class FakeVerifier:
    def __init__(self, chain): self.chain=chain
    def block(self): return 100
    def verify(self, terms, tx_hash): return VerifiedPayment(tx_hash,101,BLOCK,1050)

@pytest.fixture
def setup(monkeypatch):
    for key,value in dict(payments_enabled=True,usdc_address=TOKEN,treasury_address=TREASURY,payment_reservation_seconds=900,payment_confirmations=12,payment_require_finalized=True,payment_max_active_orders=3).items(): monkeypatch.setattr(settings,key,value)
    engine=create_engine('sqlite://'); Base.metadata.create_all(engine)
    with Session(engine,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),User(wallet=OWNER),User(wallet=OTHER)]);s.commit()
        clock=[1000]; service=CheckoutService(s,FakeVerifier,lambda:clock[0]); yield s,service,clock

def reserve(service,x=0,owner=OWNER): return service.reserve(owner,x,0,10,10,lambda *args:4990000)

def test_unique_amount_and_resume(setup):
    s,c,t=setup;a=reserve(c);b=reserve(c,10)
    assert a['amount']==4990000 and b['amount']==4990001
    assert c.list(OWNER)[0]['token']==TOKEN
    assert c.list(OTHER)==[]

def test_settlement_idempotent(setup):
    s,c,t=setup;a=reserve(c)
    assert c.confirm(a['id'],OWNER,HASH)['ok']
    assert c.confirm(a['id'],OWNER,HASH)['ok']
    assert s.get(User,OWNER).credits==3
    assert s.scalar(select(func.count()).select_from(PaymentEvidence))==1
    assert s.get(Cell,(0,0)).order_id==a['id']

def test_wrong_owner_and_replay(setup):
    s,c,t=setup;a=reserve(c);b=reserve(c,10)
    with pytest.raises(HTTPException) as e:c.confirm(a['id'],OTHER,HASH)
    assert e.value.status_code==404
    c.confirm(a['id'],OWNER,HASH)
    with pytest.raises(HTTPException) as e:c.confirm(b['id'],OWNER,HASH)
    assert e.value.status_code==409
    s.rollback();assert s.get(User,OWNER).credits==3

def test_on_time_payment_reclaims_expired_free_space(setup):
    s,c,t=setup;a=reserve(c);t[0]=2000
    assert c.confirm(a['id'],OWNER,HASH)['ok']
    assert s.get(Cell,(0,0)).order_id==a['id']

def test_on_time_payment_conflict_enters_review(setup):
    s,c,t=setup;a=reserve(c);t[0]=2000;b=reserve(c,owner=OTHER)
    r=c.confirm(a['id'],OWNER,HASH)
    assert r=={'ok':False,'status':'payment_review','outcome':'space_unavailable'}
    assert s.get(Cell,(0,0)).order_id==b['id'] and s.get(User,OWNER).credits==0
    assert c.confirm(a['id'],OWNER,HASH)==r
    assert c.reviews()[0]['tx_hash']==HASH

def test_late_payment_review(setup):
    s,c,t=setup;a=reserve(c);t[0]=2100
    i=s.get(PaymentIntent,a['id']);r=c.settle(a['id'],OWNER,c.terms(i),VerifiedPayment(HASH,200,BLOCK,2000))
    assert r['outcome']=='late_payment' and s.get(User,OWNER).credits==0
    assert s.get(Cell,(0,0)) is None

def test_reservation_collision(setup):
    s,c,t=setup;a=reserve(c)
    with pytest.raises(HTTPException):reserve(c,owner=OTHER)
    assert s.get(Cell,(0,0)).order_id==a['id']

def receipt_data():
    terms=Terms(OWNER,8453,TOKEN,TREASURY,4990000,100,1900,12,True)
    tx={'hash':HASH,'blockHash':BLOCK,'from':OWNER,'to':TOKEN,'input':'0xa9059cbb'+'0'*24+TREASURY[2:]+format(terms.amount,'064x')}
    log={'address':TOKEN,'topics':[TRANSFER_TOPIC,address_topic(OWNER),address_topic(TREASURY)],'data':'0x'+format(terms.amount,'064x')}
    receipt={'status':1,'blockNumber':101,'transactionHash':HASH,'blockHash':BLOCK,'logs':[log]}
    block={'number':101,'hash':BLOCK,'timestamp':1050}
    return terms,tx,receipt,block

def test_receipt_valid():
    terms,tx,receipt,block=receipt_data()
    assert ReceiptValidator.verify(terms,HASH,tx,receipt,block,112,101).block_time==1050

@pytest.mark.parametrize('bad',['sender','token','amount','revert','block','old','confirmations','finality','duplicate','removed','wrong_hash','calldata'])
def test_receipt_invalid(bad):
    terms,tx,r,b=receipt_data();head=112;finalized=101
    if bad=='sender':tx['from']=OTHER
    if bad=='token':r['logs'][0]['address']=OTHER
    if bad=='amount':r['logs'][0]['data']='0x'+format(1,'064x')
    if bad=='revert':r['status']=0
    if bad=='block':b['hash']=HASH
    if bad=='old':r['blockNumber']=100
    if bad=='confirmations':head=110
    if bad=='finality':finalized=100
    if bad=='duplicate':r['logs']*=2
    if bad=='removed':r['logs'][0]['removed']=True
    if bad=='wrong_hash':r['transactionHash']=BLOCK
    if bad=='calldata':tx['input']='0x'
    with pytest.raises(HTTPException):ReceiptValidator.verify(terms,HASH,tx,r,b,head,finalized)

def test_legacy_unpaid_requires_reconciliation(setup):
    s,c,t=setup
    s.add(Order(id='legacy',owner=OWNER,x=0,y=0,w=10,h=10,amount=4990000,expires=900,status='expired',start_block=50));s.commit()
    with pytest.raises(HTTPException) as e:reserve(c,20)
    assert e.value.status_code==409


def test_concurrent_confirm_credits_once(monkeypatch,tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier
    for k,v in dict(payments_enabled=True,usdc_address=TOKEN,treasury_address=TREASURY,payment_reservation_seconds=900,payment_confirmations=12,payment_require_finalized=True,payment_max_active_orders=3).items():monkeypatch.setattr(settings,k,v)
    engine=create_engine('sqlite:///'+str(tmp_path/'race.db'),connect_args={'timeout':10});Base.metadata.create_all(engine)
    with Session(engine,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),User(wallet=OWNER)]);s.commit();a=reserve(CheckoutService(s,FakeVerifier,lambda:1000))
    gate=Barrier(2)
    class RacingVerifier(FakeVerifier):
        def verify(self,terms,tx_hash):
            gate.wait(timeout=5);return super().verify(terms,tx_hash)
    def confirm():
        with Session(engine,expire_on_commit=False) as s:return CheckoutService(s,RacingVerifier,lambda:1100).confirm(a['id'],OWNER,HASH)
    with ThreadPoolExecutor(max_workers=2) as pool:
        futures=[pool.submit(confirm) for _ in range(2)]
        assert all(f.result(timeout=10)['ok'] for f in futures)
    with Session(engine) as s:
        assert s.get(User,OWNER).credits==3
        assert s.scalar(select(func.count()).select_from(PaymentEvidence))==1
