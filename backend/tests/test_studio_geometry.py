from app.studio_geometry import Rect

def test_bounds_and_alignment():
    r=Rect(100,100,100,100)
    assert r.contains(Rect(100,100,50,50))
    assert not r.contains(Rect(90,100,50,50))
    assert not r.contains(Rect(150,150,60,60))
    assert not r.contains(Rect(101,100,10,10))

def test_nonoverlapping_tiles():
    a=Rect(0,0,50,50)
    assert not a.overlaps(Rect(50,0,50,50))
    assert a.overlaps(Rect(40,0,50,50))
