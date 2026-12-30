import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine,select,func
from sqlalchemy.orm import Session
from app.db import Base
from app.models import User,Policy,Artwork,Order,StudioPlacement,ArtworkReport,OperationsEvent,Cell,PaymentEvidence
from app.moderation.service import ModerationService,ReconciliationJournal
from app.growth.service import GrowthService,PublicCatalog,utc_day
A='0x'+'11'*20;B='0x'+'22'*20;C='0x'+'33'*20
@pytest.fixture
def setup():
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),User(wallet=A),User(wallet=B),User(wallet=C),Order(id='paid',owner=A,x=0,y=0,w=100,h=100,amount=10,expires=0,status='paid'),Cell(x=0,y=0,order_id='paid')])
        for i in range(12):s.add(Artwork(id=str(i),owner=A,order_id='paid',title='Art',caption='',image='',approved=i!=11))
        s.add(StudioPlacement(artwork_id='0',order_id='paid',x=0,y=0,w=10,h=10,status='published',created=1));s.commit()
        yield s,ModerationService(s,clock=lambda:86400)
    e.dispose()
def test_duplicate_report(setup):
    s,m=setup;r=m.report('0',B,'spam',' test ');assert m.report('0',B,'spam','test')==r
    assert len(m.list())==1
    with pytest.raises(HTTPException) as exc:m.report('0',B,'fraud','different')
    assert exc.value.status_code==409
@pytest.mark.parametrize('id',['11','absent'])
def test_private_report(setup,id):
    with pytest.raises(HTTPException) as exc:setup[1].report(id,B,'spam','')
    assert exc.value.status_code==404

def test_daily_cap(setup):
    s,m=setup
    for i in range(10):m.report(str(i),B,'other','')
    with pytest.raises(HTTPException) as exc:m.report('10',B,'other','')
    assert exc.value.status_code==429

def test_remove_and_preserve_paid_space(setup):
    s,m=setup;g=GrowthService(s);g.snapshot();r=m.report('0',B,'spam','');m.report('0',C,'fraud','')
    assert m.resolve(r['id'],A,'remove','Policy violation')['status']=='removed'
    assert s.get(Order,'paid').status=='paid' and s.get(Cell,(0,0)) is not None
    assert s.get(StudioPlacement,'0').status=='removed'; assert len(m.list('removed'))==2
    assert '0' not in [x['id'] for x in PublicCatalog(s).page()['items']]
    assert '0' not in [x['id'] for x in g.frame(utc_day())['items']]
    assert s.scalar(select(func.count()).select_from(OperationsEvent))==1
    with pytest.raises(HTTPException):PublicCatalog(s).get('0')

def test_legacy_remove(setup):
    s,m=setup;m.hide('1',A,'Policy violation');assert s.get(StudioPlacement,'1').status=='removed'
    assert not s.get(Artwork,'1').approved

def test_dismiss_keeps_artwork(setup):
    s,m=setup;r=m.report('0',B,'other','');m.resolve(r['id'],A,'dismiss','No violation found');assert PublicCatalog(s).get('0');assert len(m.list('dismissed'))==1
    with pytest.raises(HTTPException):m.resolve(r['id'],A,'remove','Another decision')

def test_reason_required(setup):
    s,m=setup
    with pytest.raises(HTTPException):m.hide('0',A,'  ')
    assert s.get(Artwork,'0').approved

def test_reconciliation_notes_do_not_change_order(setup):
    s,m=setup;s.add(Order(id='review',owner=B,x=0,y=0,w=10,h=10,amount=10,expires=0,status='payment_review'));s.add(PaymentEvidence(order_id='review',tx_hash='0x'+'11'*32,block_number=10,block_hash='0x'+'22'*32,block_time=1,recorded=2,outcome='late_payment'));s.commit()
    journal=ReconciliationJournal(s);journal.add('review',A,'Contacted customer');assert journal.list('review')[0]['note']=='Contacted customer';assert s.get(Order,'review').status=='payment_review';assert s.get(PaymentEvidence,'review').outcome=='late_payment'
    with pytest.raises(HTTPException):journal.add('paid',A,'Not in review')
