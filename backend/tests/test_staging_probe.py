from types import SimpleNamespace
from app.staging_probe import assess_pulses

def test_fresh_workers():
    rows=[SimpleNamespace(name=n,status='working',updated=100) for n in ('maintenance','generation','payments')]
    assert all(assess_pulses(rows,110).values())

def test_missing_stale_error_and_future_workers():
    rows=[SimpleNamespace(name='maintenance',status='ok',updated=100),SimpleNamespace(name='generation',status='error',updated=1500),SimpleNamespace(name='payments',status='ok',updated=1600)]
    assert not any(assess_pulses(rows,1500).values());assert not any(assess_pulses([],1500).values())
