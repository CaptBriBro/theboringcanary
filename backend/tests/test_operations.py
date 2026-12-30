import base64,io
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import pytest
from fastapi import HTTPException
from pydantic import BaseModel
from PIL import Image
from sqlalchemy import create_engine,select
from sqlalchemy.orm import sessionmaker
from app.db import Base
from app.models import User,Order,Policy,OperationsPolicy,OperationsEvent,GenerationJob,GenerationRequest,PaymentIntent,PaymentWatch
from app.operations.policy import OperationsService,PolicyInput
from app.operations.generation import GenerationQueue
from app.operations.payment_watch import PaymentMonitor
from app.storage.objects import LocalStore
from app.storage.service import MediaService
from app.config import settings
from app.deploy import migrate,seed,schema_current,migration_config
from alembic import command
A='0x'+'11'*20;B='0x'+'22'*20;TX='0x'+'aa'*32
class Input(BaseModel):
    x:int=0;y:int=0;w:int=10;h:int=10;prompt:str='A canary';title:str='Canary';caption:str='Hello'
class Provider:
    def generate(self,prompt):
        buf=io.BytesIO();Image.new('RGB',(32,32),'yellow').save(buf,'PNG');return base64.b64encode(buf.getvalue()).decode()
class Broken:
    def generate(self,prompt):raise OSError('private provider response')
@pytest.fixture
def setup(tmp_path,monkeypatch):
    engine=create_engine(f'sqlite:///{tmp_path}/ops.db',connect_args={'timeout':10});Base.metadata.create_all(engine)
    factory=sessionmaker(engine,expire_on_commit=False);seed(factory)
    store=LocalStore(tmp_path/'images');monkeypatch.setattr('app.operations.generation.MediaService',lambda s:MediaService(s,store))
    monkeypatch.setattr(settings,'image_model','fixture-model');monkeypatch.setattr(settings,'ai_daily_generations',100);monkeypatch.setattr(settings,'ai_wallet_daily_generations',20)
    with factory() as s:
        s.add_all([User(wallet=A,credits=20),User(wallet=B,credits=10),Order(id='o',owner=A,x=0,y=0,w=100,h=100,amount=1,expires=0,status='paid'),Order(id='p',owner=B,x=0,y=0,w=100,h=100,amount=1,expires=100,status='reserved')]);s.commit()
    yield factory
    engine.dispose()
def q(s,provider=Provider,clock=lambda:86400):return GenerationQueue(s,provider,clock)
def fail(s,code,fn):
    with pytest.raises(HTTPException) as e:fn()
    assert e.value.status_code==code;s.rollback()
def change(s,**changes):
    svc=OperationsService(s);return svc.update(PolicyInput(**{**svc.read(),**changes}),A)
def test_revision_and_flags(setup):
    with setup() as s:
        old=OperationsService(s).read();change(s,generation=False)
        fail(s,503,lambda:q(s).enqueue('o',A,Input(),'key1'))
        fail(s,409,lambda:OperationsService(s).update(PolicyInput(**old),A))
        assert len(OperationsService(s).events())==1
        change(s,generation=True);assert q(s).enqueue('o',A,Input(),'key1')['status']=='queued'
def test_idempotent_request_and_owner(setup):
    with setup() as s:
        one=q(s).enqueue('o',A,Input(),'k');two=q(s).enqueue('o',A,Input(),'k')
        assert one['id']==two['id'] and s.get(User,A).credits==19
        fail(s,409,lambda:q(s).enqueue('o',A,Input(prompt='other'),'k'))
        fail(s,404,lambda:q(s).get(one['id'],B))
        fail(s,404,lambda:q(s).enqueue('o',B,Input(),'key'))
        fail(s,422,lambda:q(s).enqueue('o',A,Input(w=200),'other'))
def test_concurrent_enqueue(setup):
    def submit():
        with setup() as s:return q(s).enqueue('o',A,Input(),'same')['id']
    with ThreadPoolExecutor(max_workers=2) as pool: ids=list(pool.map(lambda _:submit(),range(2)))
    assert len(set(ids))==1
    with setup() as s:assert s.get(User,A).credits==19
def test_complete_private_draft(setup):
    with setup() as s:
        job=q(s).enqueue('o',A,Input(),'k');assert q(s).run_one();assert not q(s).run_one()
        result=q(s).get(job['id'],A);assert result['status']=='complete' and result['artwork_id'];assert s.get(GenerationRequest,job['id']).prompt==''
        from app.models import Artwork,StudioPlacement
        assert not s.get(Artwork,result['artwork_id']).approved and s.get(StudioPlacement,result['artwork_id']).status=='draft'
def test_cancel_once_and_budget(setup):
    with setup() as s:
        change(s,ai_budget_units=100000)
        job=q(s).enqueue('o',A,Input(),'k');fail(s,429,lambda:q(s).enqueue('o',A,Input(),'new'))
        fail(s,404,lambda:q(s).cancel(job['id'],B));q(s).cancel(job['id'],A);q(s).cancel(job['id'],A)
        assert s.get(User,A).credits==20 and q(s).budget_used(86400)==0
        assert q(s).enqueue('o',A,Input(),'new')['status']=='queued'
def test_crash_and_manual_credit(setup):
    with setup() as s:
        job=q(s).enqueue('o',A,Input(),'k');assert q(s).claim()[0]==job['id']
        assert q(s).claim() is None
        fail(s,409,lambda:q(s).cancel(job['id'],A))
        assert q(s,clock=lambda:90000).expire_running()==1
        assert q(s).get(job['id'],A)['status']=='uncertain'
        q(s).refund(job['id'],A,'Operator confirmed credit adjustment');q(s).refund(job['id'],A,'Duplicate attempt ignored')
        assert s.get(User,A).credits==20 and q(s).budget_used(86400)==100000
        assert len(OperationsService(s).events())==1 and not q(s).run_one()
def test_failure_no_retry(setup):
    with setup() as s:
        job=q(s,Broken).enqueue('o',A,Input(),'k');assert q(s,Broken).run_one()
        assert q(s).get(job['id'],A)['status']=='uncertain';assert s.get(User,A).credits==19;assert not q(s,Broken).run_one()
def test_pause_queue_claim(setup):
    with setup() as s:
        job=q(s).enqueue('o',A,Input(),'k');change(s,maintenance=True);assert not q(s).run_one();assert q(s).get(job['id'],A)['status']=='queued'
        for f in ('registrations','messaging','checkout','generation'):fail(s,503,lambda:OperationsService(s).require(f))
        change(s,maintenance=False);assert q(s).run_one()
def test_worker_claim_is_exclusive(setup):
    with setup() as s:q(s).enqueue('o',A,Input(),'k')
    def claim():
        with setup() as s:return q(s).claim()
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(lambda _:claim(),range(2)))
    assert sum(r is not None for r in results)==1
def intent(s):
    s.add(PaymentIntent(order_id='p',owner=B,chain_id=8453,token='0x'+'33'*20,treasury='0x'+'44'*20,amount=1,quoted_amount=1,start_block=1,expires=100,confirmations=12,require_finalized=True));s.commit()
def test_payment_watch(setup,monkeypatch):
    monkeypatch.setattr(settings,'payments_enabled',True)
    class FixtureCheckout:
        def __init__(self,s):self.s=s
        def confirm(self,id,owner,tx):
            o=self.s.get(Order,id);o.status='paid';o.tx_hash=tx;self.s.commit();return {'status':'paid'}
    with setup() as s:
        intent(s);m=PaymentMonitor(s,lambda:100,FixtureCheckout)
        fail(s,404,lambda:m.register('p',A,TX));assert m.register('p',B,TX)['status']=='pending';assert m.register('p',B,TX)['attempts']==0
        fail(s,409,lambda:m.register('p',B,'0x'+'bb'*32));assert m.step();assert m.list(B)[0]['status']=='paid';assert not m.step();assert m.list(A)==[]
def test_watch_retry_and_disable(setup,monkeypatch):
    class FixtureCheckout:
        def __init__(self,s):pass
        def confirm(self,*a):raise HTTPException(409,'awaiting finality')
    with setup() as s:
        intent(s);m=PaymentMonitor(s,lambda:100,FixtureCheckout);m.register('p',B,TX)
        monkeypatch.setattr(settings,'payments_enabled',False);assert not m.step();monkeypatch.setattr(settings,'payments_enabled',True)
        assert m.step();assert not m.step();assert m.list(B)[0]['attempts']==1
        m=PaymentMonitor(s,lambda:100+86400,FixtureCheckout);assert m.step();assert m.list(B)[0]['status']=='manual_review'
def test_upgrade_versioned_and_unversioned(tmp_path):
    for stamped in (True,False):
        engine=create_engine(f'sqlite:///{tmp_path}/{stamped}.db')
        with engine.begin() as conn:
            cfg=migration_config();cfg.attributes['connection']=conn;command.upgrade(cfg,'0001_baseline')
            from sqlalchemy import text
            conn.execute(text("INSERT INTO users(wallet,credits) VALUES (:w,7)"),{'w':A})
            if not stamped:conn.execute(text('DROP TABLE alembic_version'))
        migrate(engine);factory=sessionmaker(engine);seed(factory)
        with engine.connect() as conn:assert schema_current(conn)
        with factory() as s:assert s.get(User,A).credits==7 and s.get(OperationsPolicy,1)
