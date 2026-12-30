from app.pricing import PricingEngine

def test_gradient_and_occupancy():
    p=PricingEngine(10000,50,0)
    assert p.quote(0,1,1,0)==500000
    assert p.quote(999,1,1,0)==10000
    assert p.quote(999,1,1,9000)==50000
    assert p.quote(0,10,20,0)>=p.quote(10,10,20,0)

def test_minimum():
    assert PricingEngine(10000,50,4990000).quote(990,10,10,0)==4990000
