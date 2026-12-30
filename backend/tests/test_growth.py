import io
from datetime import datetime,timezone
import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from PIL import Image
from app.db import Base
from app.models import User,Policy,Artwork,Order,StudioPlacement,GrowthDaily,GrowthReferral,WallSnapshot
from app.growth.service import GrowthService,PublicCatalog,utc_day
from app.growth.cards import SocialCard

A='0x'+'11'*20;B='0x'+'22'*20;C='0x'+'33'*20
@pytest.fixture
def setup():
    engine=create_engine('sqlite://');Base.metadata.create_all(engine)
    with Session(engine,expire_on_commit=False) as s:
        s.add_all([Policy(id=1),User(wallet=A),User(wallet=B),User(wallet=C),Order(id='paid',owner=A,x=0,y=0,w=100,h=100,amount=1,expires=0,status='paid'),Order(id='unpaid',owner=B,x=200,y=0,w=100,h=100,amount=1,expires=0,status='reserved')])
        for id,order,owner,approved in [('a','paid',A,True),('b','paid',A,True),('draft','paid',A,False),('unpaid','unpaid',B,True)]:
            s.add(Artwork(id=id,order_id=order,owner=owner,title='Art '+id,caption='Caption',image='PRIVATE',approved=approved))
        s.add(StudioPlacement(artwork_id='a',order_id='paid',x=10,y=20,w=30,h=40,status='published',created=1));s.commit()
        yield s,GrowthService(s)
    engine.dispose()
def test_catalog_only_public_paid_and_geometry(setup):
    s,g=setup;result=g.catalog.page();assert [a['id'] for a in result['items']]==['a','b'];assert result['items'][0]['x']==10;assert result['items'][1]['w']==100;assert 'image' not in result['items'][0]
@pytest.mark.parametrize('id',['draft','unpaid','missing'])
def test_catalog_rejects_private(setup,id):
    with pytest.raises(HTTPException) as e:setup[1].catalog.get(id)
    assert e.value.status_code==404
def test_cursor(setup):
    _,g=setup;p=g.catalog.page(limit=1);assert p['next']=='a';assert g.catalog.page(p['next'],1)['next'] is None

def test_referral_idempotent_and_immutable(setup):
    s,g=setup;assert g.claim(B,'a')=={'attributed':True};assert g.claim(B,'a')=={'attributed':True};s.rollback()
    with pytest.raises(HTTPException) as e:g.claim(B,'b')
    assert e.value.status_code==409;s.rollback();assert g.overview()['attributed_wallets']==1
@pytest.mark.parametrize('wallet,id,status',[(A,'a',422),(B,'draft',404),('0x'+'44'*20,'a',403)])
def test_referral_invalid(setup,wallet,id,status):
    with pytest.raises(HTTPException) as e:setup[1].claim(wallet,id)
    assert e.value.status_code==status

def test_counts_are_aggregate(setup):
    s,g=setup;g.record('wall_view');g.record('wall_view');g.record('share_click');assert g.overview()['events']=={'art_view':0,'share_click':1,'wall_view':2}
    with pytest.raises(HTTPException):g.record('arbitrary')

def test_cleanup(setup):
    s,g=setup;s.add(GrowthDaily(day='2000-01-01',event='wall_view',count=1));s.commit();assert g.cleanup()['daily_counters_removed']==1

def test_snapshot_and_revocation(setup):
    s,g=setup;assert g.snapshot()['created'];assert not g.snapshot()['created'];assert g.history()[0]['sold_pixels']==10000
    frame=g.frame(utc_day());assert len(frame['items'])==2
    s.get(Artwork,'a').approved=False;s.commit();assert [a['id'] for a in g.frame(utc_day())['items']]==['b']

def test_social_card_dimensions_and_format(setup):
    _,g=setup;buf=io.BytesIO();Image.new('RGB',(100,150),'yellow').save(buf,'WEBP');data=SocialCard.render(buf.getvalue(),g.catalog.get('a'))
    with Image.open(io.BytesIO(data)) as im:assert im.format=='JPEG' and im.size==(1200,630)

def test_wallet_gallery_is_filtered_and_private(setup):
    s,g=setup
    assert [a['id'] for a in g.catalog.page(owner=A.upper().replace('0X','0x'))['items']]==['a','b']
    assert g.catalog.page(owner=B)['items']==[]
    assert g.catalog.page(owner=C)['items']==[]
    assert g.catalog.page(owner=A,limit=1)['next']=='a'
    assert [a['id'] for a in g.catalog.page(owner=A,after='a')['items']]==['b']
    s.get(Artwork,'a').approved=False;s.commit()
    assert [a['id'] for a in g.catalog.page(owner=A)['items']]==['b']

@pytest.mark.parametrize('bad',['javascript:alert(1)','0x'+'00'*20,'0x123',''])
def test_wallet_gallery_invalid_address(setup,bad):
    with pytest.raises(HTTPException) as e:setup[1].catalog.page(owner=bad)
    assert e.value.status_code==422
