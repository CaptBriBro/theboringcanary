import pytest,time
from datetime import datetime,timezone
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from app.db import Base
from app.models import Policy,User,OperationsPolicy,SaaSPurchase,PaymentEvidence,BusinessMember
from app.saas.service import SaaSService,DAY
from app.config import settings
from app.payments import VerifiedPayment
from app.commerce.service import CreditShop,RefundRegistry
from app.commerce.report import CommerceReport
from app.finance.service import ReportPeriod
from app.operations.payment_watch import PaymentMonitor
from app.business.service import BusinessService
from app.connect.service import ConnectService
A='0x'+'11'*20;B='0x'+'22'*20;T='0x'+'33'*20;TREASURY='0x'+'44'*20
H='0x'+'aa'*32;R='0x'+'bb'*32;H2='0x'+'dd'*32;BLOCK='0x'+'cc'*32
KEY='abcdefghijklmnop';OTHER='qrstuvwxyzabcdef'
class Fake:
    def __init__(self,chain):pass
    def block(self):return 100
    def verify(self,terms,h):return VerifiedPayment(h,102 if h==R else 101,BLOCK,2050 if h==R else 1050)
class Late(Fake):
    def verify(self,terms,h):return VerifiedPayment(h,102 if h==R else 101,BLOCK,2050 if h==R else 2000)
@pytest.fixture
def setup(monkeypatch):
    for key,value in dict(payments_enabled=True,credit_shop_enabled=True,saas_checkout_enabled=True,saas_limits_enabled=True,usdc_address=T,treasury_address=TREASURY,evm_chain_id=84532,payment_reservation_seconds=900,payment_confirmations=12,payment_require_finalized=True,payment_max_active_orders=3).items():monkeypatch.setattr(settings,key,value)
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),User(wallet=A),User(wallet=B),OperationsPolicy(id=1)]);s.commit();clock=[1000];yield s,SaaSService(s,Fake,lambda:clock[0]),clock

def fail(s,code,f):
    with pytest.raises(HTTPException) as e:f()
    assert e.value.status_code==code;s.rollback()

def test_disable_and_idempotency(setup,monkeypatch):
    s,c,t=setup;p=c.reserve(A,'creator',30,KEY);assert p['amount']==9990000
    monkeypatch.setattr(settings,'saas_checkout_enabled',False);assert not c.catalog()['enabled'];assert c.reserve(A,'creator',30,KEY)==p
    fail(s,409,lambda:c.reserve(A,'creator',365,KEY));fail(s,503,lambda:c.reserve(B,'creator',30,KEY))

def test_snapshot_and_expiry(setup):
    s,c,t=setup;p=c.reserve(A,'business',30,KEY);c.configure(B,'business',31_000_000,300_000_000,2,2,False)
    assert c.reserve(A,'business',30,KEY)==p;fail(s,404,lambda:c.confirm(p['id'],B,H));assert not c.list(B)
    t[0]=1100;assert c.confirm(p['id'],A,H)['ok'];assert c.confirm(p['id'],A,H)['ok'];assert c.entitlement(A)=={'id':'business','sites':10,'seats':5,'ends':1100+30*DAY}
    t[0]=1100+30*DAY;assert c.entitlement(A)['id']=='free';assert c.report()['active_counts']=={}

def test_renewal_and_plan_change(setup):
    s,c,t=setup;p=c.reserve(A,'creator',30,KEY);c.confirm(p['id'],A,H)
    fail(s,409,lambda:c.reserve(A,'business',30,OTHER));q=c.reserve(A,'creator',365,OTHER);c.confirm(q['id'],A,H2)
    assert c.entitlement(A)['ends']==1000+30*DAY;assert s.get(SaaSPurchase,q['id']).starts==1000+30*DAY
    t[0]=1000+30*DAY;assert c.entitlement(A)['ends']==1000+395*DAY
    t[0]=1000+395*DAY;assert c.entitlement(A)['id']=='free'

def test_one_active_reservation_and_shared_hash(setup):
    s,c,t=setup;p=c.reserve(A,'creator',30,KEY);fail(s,409,lambda:c.reserve(A,'creator',30,OTHER))
    # match catalog amounts with credit checkout; shared amount and hash registry
    c.configure(B,'creator',4_990_000,99_900_000,3,1,True)
    q=c.reserve(B,'creator',30,KEY);credit=CreditShop(s,Fake,lambda:1000);r=credit.reserve(B,'starter',OTHER);assert q['amount']+1==r['amount']
    c.confirm(q['id'],B,H);fail(s,409,lambda:credit.confirm(r['id'],B,H));assert s.get(User,B).credits==0

def test_late_refund_and_report(setup):
    s,c,t=setup;p=c.reserve(A,'pro',365,KEY);late=SaaSService(s,Late,lambda:2001);assert late.confirm(p['id'],A,H)['status']=='payment_review';assert late.entitlement(A)['id']=='free'
    RefundRegistry(s,Late,lambda:2100).record(p['id'],B,R);assert late.list(A)[0]['refund_hash']==R
    day=datetime.fromtimestamp(2050,timezone.utc).date();period=ReportPeriod(day,day);g=CommerceReport(s).report(period)[0];assert g['saas_review_units']==g['saas_refund_units']==str(p['amount']);assert 'saas_purchase' in CommerceReport(s).export(period)

def test_conflicting_expired_reservations(setup):
    s,c,t=setup;p=c.reserve(A,'creator',30,KEY);t[0]=1901;q=c.reserve(A,'business',30,OTHER)
    c.confirm(q['id'],A,H2);assert c.confirm(p['id'],A,H)['outcome']=='subscription_conflict';assert c.entitlement(A)['id']=='business'

def test_quota_new_resources_only(setup,monkeypatch):
    s,c,t=setup;monkeypatch.setattr(settings,'saas_limits_enabled',True)
    partner=ConnectService(s);site=partner.create(A,'example.org','Site');fail(s,429,lambda:partner.create(A,'second.org','Second'));partner.disable(A,site['id']);partner.create(A,'second.org','Second')
    biz=BusinessService(s);w=biz.create(A,'Team')['id'];fail(s,429,lambda:biz.invite(A,w,B,'operator'))
    # Seed a verified prepaid term spanning wall clock, so enforcement uses its real clock.
    now=int(time.time());t[0]=now;p=c.reserve(A,'business',30,KEY);c.confirm(p['id'],A,H)
    biz.invite(A,w,B,'operator');biz.respond(B,w,True);assert biz.access(B,w)[1]=='operator';partner.create(A,'third.org','Third')
    r=s.get(SaaSPurchase,p['id']);r.starts=now-100;r.ends=now-1;s.commit()
    assert biz.access(B,w)[1]=='operator';fail(s,429,lambda:partner.create(A,'fourth.org','Fourth'));fail(s,429,lambda:biz.invite(A,w,'0x'+'55'*20,'operator'))

def test_payment_watcher(setup,monkeypatch):
    s,c,t=setup;p=c.reserve(A,'creator',30,KEY);monkeypatch.setattr('app.saas.service.SaaSService',lambda s:c);m=PaymentMonitor(s,lambda:1000);m.register(p['id'],A,H);assert m.step();assert c.entitlement(A)['id']=='creator';assert m.list(A)[0]['status']=='paid'

def test_migration_previous(tmp_path):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from app.deploy import migrate,migration_config
    e=create_engine(f'sqlite:///{tmp_path}/saas.db')
    with e.begin() as conn:
        cfg=migration_config();cfg.attributes['connection']=conn;command.upgrade(cfg,'0007_business')
    with Session(e) as s:s.add(User(wallet=A));s.commit()
    migrate(e)
    with e.connect() as conn:assert not compare_metadata(MigrationContext.configure(conn,opts={'compare_type':True}),Base.metadata)
    with Session(e) as s:assert s.get(User,A)

def test_checkout_requires_effective_limits(setup,monkeypatch):
    s,c,t=setup;monkeypatch.setattr(settings,'saas_limits_enabled',False);assert not c.catalog()['enabled'];fail(s,503,lambda:c.reserve(A,'creator',30,KEY))
