import pytest
from datetime import datetime,timezone
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db import Base
from app.models import Policy,User,Order,PaymentEvidence,PaymentIntent,VerifiedRefund,OperationsPolicy,Cell
from app.config import settings
from app.checkout import CheckoutService
from app.commerce.service import CreditShop,RefundRegistry,PACKAGES
from app.commerce.report import CommerceReport
from app.finance.service import ReportPeriod
from app.payments import VerifiedPayment,ReceiptValidator,TRANSFER_TOPIC,address_topic
from app.operations.payment_watch import PaymentMonitor

A='0x'+'11'*20;B='0x'+'22'*20;T='0x'+'33'*20;TREASURY='0x'+'44'*20
H='0x'+'aa'*32;R='0x'+'bb'*32;BLOCK='0x'+'cc'*32
KEY='abcdefghijklmnop';OTHER='qrstuvwxyzabcdef'

class Fake:
    def __init__(self,chain):pass
    def block(self):return 100
    def verify(self,terms,h):return VerifiedPayment(h,102 if h==R else 101,BLOCK,2050 if h==R else 1050)

class Late(Fake):
    def verify(self,terms,h):return VerifiedPayment(h,102 if h==R else 101,BLOCK,2050 if h==R else 2000)

@pytest.fixture
def setup(monkeypatch):
    for key,value in dict(payments_enabled=True,credit_shop_enabled=True,usdc_address=T,treasury_address=TREASURY,evm_chain_id=84532,payment_reservation_seconds=900,payment_confirmations=12,payment_require_finalized=True,payment_max_active_orders=3).items():monkeypatch.setattr(settings,key,value)
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),User(wallet=A),User(wallet=B),OperationsPolicy(id=1)]);s.commit();clock=[1000];yield s,CreditShop(s,Fake,lambda:clock[0]),clock

def fail(s,code,f):
    with pytest.raises(HTTPException) as e:f()
    assert e.value.status_code==code;s.rollback()

def test_catalog_default_and_gate(setup,monkeypatch):
    s,c,t=setup;assert c.catalog()['enabled'];monkeypatch.setattr(settings,'credit_shop_enabled',False);assert not c.catalog()['enabled'];fail(s,503,lambda:c.reserve(A,'starter',KEY))

def test_shared_references_and_key(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);assert p['credits']==10 and p['amount']==4990000
    assert c.reserve(A,'starter',KEY)['id']==p['id'];fail(s,409,lambda:c.reserve(A,'creator',KEY))
    wall=CheckoutService(s,Fake,lambda:1000).reserve(A,0,0,10,10,lambda *args:4990000)
    assert wall['amount']==4990001;assert len(list(s.scalars(select(Cell))))==1
    assert c.reserve(B,'starter',KEY)['amount']==4990000

def test_credit_settlement_and_isolation(setup):
    s,c,t=setup;p=c.reserve(A,'creator',KEY);fail(s,404,lambda:c.confirm(p['id'],B,H));assert not c.list(B)
    assert c.confirm(p['id'],A,H)['ok'];assert c.confirm(p['id'],A,H)['ok'];assert s.get(User,A).credits==30
    assert not list(s.scalars(select(Cell)));assert not list(s.scalars(select(Order)));assert s.get(PaymentEvidence,p['id']).outcome=='credits_allocated'

def test_cross_product_replay(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);wall=CheckoutService(s,Fake,lambda:1000);o=wall.reserve(A,0,0,10,10,lambda *a:4990000);c.confirm(p['id'],A,H);fail(s,409,lambda:wall.confirm(o['id'],A,H));assert s.get(User,A).credits==10

def test_reverse_replay(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);wall=CheckoutService(s,Fake,lambda:1000);o=wall.reserve(A,0,0,10,10,lambda *a:4990000);wall.confirm(o['id'],A,H);fail(s,409,lambda:c.confirm(p['id'],A,H));assert s.get(User,A).credits==3

def test_expired_on_time_and_pause(setup,monkeypatch):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);t[0]=3000;assert c.list(A)[0]['status']=='expired';monkeypatch.setattr(settings,'credit_shop_enabled',False);assert c.confirm(p['id'],A,H)['ok']

def test_late_payment_refund(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);c.verifier_factory=Late;assert c.confirm(p['id'],A,H)['status']=='payment_review';assert s.get(User,A).credits==0
    rr=RefundRegistry(s,Late,lambda:2100);r=rr.record(p['id'],B,R);assert r['tx_hash']==R;assert rr.record(p['id'],B,R)==r;assert c.list(A)[0]['refund_hash']==R;assert s.get(PaymentEvidence,p['id']).tx_hash==H;fail(s,409,lambda:rr.record(p['id'],B,'0x'+'dd'*32))

def test_paid_not_refundable(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);c.confirm(p['id'],A,H);fail(s,409,lambda:RefundRegistry(s,Fake).record(p['id'],B,R))

def test_refund_reverse_terms(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);c.verifier_factory=Late;c.confirm(p['id'],A,H)
    class Checked(Fake):
        def verify(self,terms,h):
            assert (terms.owner,terms.treasury,terms.token,terms.amount,terms.start_block,terms.require_finalized)==(TREASURY,A,T,p['amount'],101,True)
            n=102;tx={'hash':h,'blockHash':BLOCK,'from':TREASURY,'to':T,'input':'0xa9059cbb'+'0'*24+A[2:]+format(p['amount'],'064x')}
            receipt={'status':1,'blockNumber':n,'blockHash':BLOCK,'transactionHash':h,'logs':[{'address':T,'topics':[TRANSFER_TOPIC,address_topic(TREASURY),address_topic(A)],'data':'0x'+format(p['amount'],'064x')}]}
            return ReceiptValidator.verify(terms,h,tx,receipt,{'number':n,'hash':BLOCK,'timestamp':2050},113,102)
    assert RefundRegistry(s,Checked).record(p['id'],B,R)['tx_hash']==R

def test_refund_replay_and_accounting(setup):
    s,c,t=setup;p=c.reserve(A,'starter',KEY);c.verifier_factory=Late;c.confirm(p['id'],A,H);RefundRegistry(s,Late).record(p['id'],B,R)
    q=c.reserve(B,'starter',OTHER);fail(s,409,lambda:c.confirm(q['id'],B,R))
    day=datetime.fromtimestamp(2050,timezone.utc).date();period=ReportPeriod(day,day);report=CommerceReport(s,).report(period)[0];assert report['credit_refund_units']==report['credit_review_units']=='4990000';assert report['credits_granted']==0
    assert 'credit_refund' in CommerceReport(s).export(period)

def test_monitor_credit_dispatch(setup,monkeypatch):
    s,c,t=setup;p=c.reserve(A,'starter',KEY)
    # Exercise actual dispatch with injected verifier; no network calls.
    import app.commerce.service as module
    cls=module.CreditShop
    monkeypatch.setattr(module,'CreditShop',lambda session:cls(session,Fake,lambda:1000))
    m=PaymentMonitor(s,lambda:1000);m.register(p['id'],A,H);assert m.step();assert m.list(A)[0]['status']=='paid';assert s.get(User,A).credits==10

def test_wall_review_refund(setup):
    s,c,t=setup;w=CheckoutService(s,Late,lambda:1000);o=w.reserve(A,0,0,10,10,lambda *a:4990000);assert w.confirm(o['id'],A,H)['status']=='payment_review';RefundRegistry(s,Late).record(o['id'],B,R);assert w.list(A)[0]['refund_hash']==R;assert w.reviews()[0]['refund_hash']==R;assert not list(s.scalars(select(Cell)))
