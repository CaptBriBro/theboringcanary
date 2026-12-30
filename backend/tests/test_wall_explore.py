import time
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Order,Cell,Policy
from app.pricing import PricingEngine
from app.wall_explore import suggest,WallDiscovery,occupied_prefix

P=PricingEngine(10000,50,4990000)

def test_minimum_and_exact_budget():
    assert suggest([],P,0,4989999)==[]
    result=suggest([],P,0,4990000)
    assert result==[dict(x=0,y=990,w=10,h=10,amount=4990000)]

def test_presets_are_ordered_and_exact():
    items=suggest([],P,0,10**12)
    assert [r['w'] for r in items]==[100,50,20,10]
    for r in items:
        assert r['y']==1000-r['h']
        assert r['amount']==P.quote(r['y'],r['w'],r['h'],0)

def test_full_wall_and_overlapping_union():
    assert suggest([(0,0,1000,1000)],P,0,10**12)==[]
    assert occupied_prefix([(0,0,20,20),(10,10,20,20)])[-1][-1]==7

def test_occupied_bottom_forces_higher_price():
    result=suggest([(0,950,1000,50)],P,0,10**12)
    assert all(r['y']+r['h']<=950 for r in result)
    assert all(r['amount']==P.quote(r['y'],r['w'],r['h'],0) for r in result)

def test_budget_includes_occupancy_multiplier():
    assert suggest([],P,9000,4990000)==[]

def test_active_reservations_block_expired_do_not_and_policy_is_live():
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e) as s:
        s.add(Policy(id=1));now=int(time.time())
        for id,x,w,expires,status in [('paid',0,10,0,'paid'),('active',10,10,now+600,'reserved'),('expired',20,10,now-1,'reserved')]:
            s.add(Order(id=id,owner='0x'+'11'*20,x=x,y=990,w=w,h=10,amount=1,expires=expires,status=status))
        s.add(Cell(x=0,y=990,order_id='paid'));s.commit()
        r=WallDiscovery(s).budget(4990000)['items'];assert r==[dict(x=20,y=990,w=10,h=10,amount=4990000)]
        s.get(Policy,1).minimum_units=5_000_000;s.commit();assert not WallDiscovery(s).budget(4990000)['items']
    e.dispose()
