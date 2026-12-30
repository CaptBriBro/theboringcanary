import sys
import subprocess
from pathlib import Path
import validate_release as v

def test_pytest_summary_and_skip():
    assert v.test_counts('210 passed, 3 skipped in 23.17s\n')=={'passed':210,'skipped':3}
    assert v.test_counts('2 passed, 38 deselected in 5.67s\n')=={'passed':2,'deselected':38}

def test_node_summary():
    assert v.test_counts('# tests 35\n# pass 35\n# fail 0\n# cancelled 0\n# skipped 0\n# todo 0\n')=={'passed':35,'failed':0,'cancelled':0,'skipped':0,'todo':0}

def test_partial_not_pass(monkeypatch):
    monkeypatch.setattr(v.subprocess,'run',lambda *a,**kw:subprocess.CompletedProcess([],0,'1 passed, 2 skipped in 0.1s',''))
    assert v.check('partial',[],Path('.'),{})['status']=='partial'

def test_timeout_blocked(monkeypatch):
    def timeout(*a,**kw):raise subprocess.TimeoutExpired([],1)
    monkeypatch.setattr(v.subprocess,'run',timeout)
    assert v.check('timeout',[],Path('.'),{},timeout=1)['status']=='blocked'

def test_isolation(tmp_path,monkeypatch):
    for key in ('BUSINESS_MAIL_EXPERIMENTAL','OFFLINE_MAIL_EXPERIMENTAL','PAYMENTS_ENABLED','SAAS_CHECKOUT_ENABLED'):
        monkeypatch.setenv(key,'true')
        assert v.isolated_env(tmp_path)[key]=='false'
    monkeypatch.setenv('OPENAI_API_KEY','secret')
    assert v.isolated_env(tmp_path)['OPENAI_API_KEY']==''
