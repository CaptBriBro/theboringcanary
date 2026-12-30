import csv, io
from datetime import date
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Order, PaymentIntent, PaymentEvidence, GenerationJob, GenerationRequest, GrowthReferral, Policy, User, GrowthDaily
from app.finance.service import FinanceService, ReportPeriod, safe

A='0x'+'11'*20; T='0x'+'22'*20; TREASURY='0x'+'33'*20
P=ReportPeriod(date(2026,1,1),date(2026,1,2)); NOW=P.lower
@pytest.fixture
def s():
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    with Session(engine) as session:
        session.add_all([Policy(id=1),User(wallet=A,credits=7)]);session.commit();yield session
    engine.dispose()
def receipt(s,id,*,chain=8453,amount=10_000_000,when=NOW, y=0,status='paid',evidence=True,outcome=None,token=T,treasury=TREASURY):
    tx='0x'+id.encode().hex().ljust(64,'0');s.add(Order(id=id,owner=A,x=0,y=y,w=10,h=10,amount=amount,expires=when+100,status=status,tx_hash=tx))
    if evidence:
        s.add(PaymentIntent(order_id=id,owner=A,chain_id=chain,token=token,treasury=treasury,amount=amount,quoted_amount=amount,start_block=1,expires=when+100,confirmations=12,require_finalized=True))
        s.add(PaymentEvidence(order_id=id,tx_hash=tx,block_number=2,block_hash='0x'+'aa'*32,block_time=when,recorded=when+500,outcome=outcome or ('allocated' if status=='paid' else 'late_payment')))
    s.commit()
def job(s,id,order,status,started,estimate=100000):
    s.add(GenerationJob(id=id,owner=A,created=NOW,status=status));s.flush()
    s.add(GenerationRequest(id=id,owner=A,order_id=order,request_key=id,fingerprint='x',prompt='',title='x',caption='',x=0,y=0,w=10,h=10,estimate_units=estimate,model='test',created=NOW,started=started));s.commit()
def test_empty(s):
    r=FinanceService(s).report(P);assert r['currency_groups']==[] and r['ai']['actual_cost_usd_micros'] is None
    assert r['wall']['sold_pixels']==0 and r['wall']['remaining_raw_quote_units']=='255000000000'
def test_receipts_and_review_separate(s):
    receipt(s,'a');receipt(s,'b',status='payment_review',amount=5_000_000,y=10);receipt(s,'c',evidence=False,y=20)
    r=FinanceService(s).report(P);g=r['currency_groups'][0]
    assert (g['allocated_units'],g['review_units'],g['orders'],g['pixels'])==('10000000','5000000',1,100)
    assert r['legacy_missing_evidence_all_time']==1 and r['wall']['sold_pixels']==200
    assert g['average_order_units']=='10000000'
def test_network_token_treasury_isolation(s):
    receipt(s,'a');receipt(s,'b',chain=84532,y=10);receipt(s,'c',token='0x'+'44'*20,y=20);receipt(s,'d',treasury='0x'+'55'*20,y=30)
    groups=FinanceService(s).report(P)['currency_groups'];assert len(groups)==4 and all(g['allocated_units']=='10000000' for g in groups)
def test_date_boundaries_and_daily(s):
    receipt(s,'a',when=P.lower-1);receipt(s,'b',when=P.lower,y=10,amount=10_000_001);receipt(s,'c',when=P.upper-1,y=20,amount=10_000_002);receipt(s,'d',when=P.upper,y=30,amount=10_000_003)
    g=FinanceService(s).report(P)['currency_groups'][0];assert g['orders']==2 and [d['allocated_units'] for d in g['daily']]==['10000001','10000002']
def test_referral_temporal_and_band(s):
    s.add(GrowthReferral(wallet=A,referrer='0x'+'77'*20,artwork_id='art',created=NOW+1));s.commit()
    receipt(s,'a',y=0);receipt(s,'b',y=810,when=NOW+2,amount=10_000_001)
    g=FinanceService(s).report(P)['currency_groups'][0];assert g['referred_units']=='10000001' and g['referred_wallets']==1
    assert [b['orders'] for b in g['bands']]==[1,0,0,0,1]
def test_ai_started_queued_uncertain_and_legacy(s):
    receipt(s,'a');job(s,'one','a','complete',NOW);job(s,'two','a','uncertain',NOW+1);job(s,'three','a','queued',None);job(s,'four','a','cancelled',None);job(s,'five','a','complete',NOW-1)
    s.add(GenerationJob(id='old',owner=A,created=NOW,status='complete'));s.commit()
    r=FinanceService(s).report(P);assert r['ai']['estimated_started_usd_micros']=='200000' and r['ai']['queued_estimate_usd_micros_all_time']=='100000' and r['ai']['legacy_jobs_without_estimate']==1
    assert r['recent_orders'][0]['lifetime_estimated_ai_usd_micros']=='300000' and r['credits_balance_all_time']==7
    assert r['ai']['status_counts']=={'complete':1,'uncertain':1}
def test_forecast_top_vs_bottom_and_overlap(s):
    f=FinanceService(s);before=int(f.forecast()['remaining_raw_quote_units']);receipt(s,'a',y=0)
    after=int(f.forecast()['remaining_raw_quote_units']);assert 49_000_000<before-after<50_000_001
    receipt(s,'b',y=0,amount=10_000_001);assert not f.forecast()['available']
def test_csv_exact_and_escaped(s):
    receipt(s,'=cmd',amount=10_000_003);job(s,'one','=cmd','complete',NOW)
    r=list(csv.DictReader(io.StringIO(FinanceService(s).export(P))))[0]
    assert r['order_id']=="'=cmd" and r['received_usdc']=='10.000003' and r['lifetime_estimated_ai_usd']=='0.100000'
    assert safe('  +formula').startswith("'") and safe('\tformula').startswith("'")
def test_mismatch_and_max_period(s):
    receipt(s,'a');s.get(PaymentEvidence,'a').tx_hash='0x'+'ff'*32;s.commit()
    assert FinanceService(s).report(P)['currency_groups']==[]
    with pytest.raises(HTTPException):ReportPeriod(date(2025,1,1),date(2026,2,1))
    with pytest.raises(HTTPException):ReportPeriod(date(2026,2,1),date(2026,1,1))
def test_growth_and_limit(s,monkeypatch):
    s.add(GrowthDaily(day='2026-01-01',event='wall_view',count=8));s.commit()
    assert FinanceService(s).report(P)['growth_events']['wall_view']==8
    receipt(s,'a');receipt(s,'b',y=10,amount=10_000_001);monkeypatch.setattr(FinanceService,'MAX_RECEIPTS',1)
    with pytest.raises(HTTPException):FinanceService(s).report(P)
