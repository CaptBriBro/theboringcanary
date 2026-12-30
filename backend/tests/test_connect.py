import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Policy,User
from app.connect.service import ConnectService,domain_name
W='0x'+'11'*20; OTHER='0x'+'22'*20; ADMIN='0x'+'33'*20
@pytest.fixture
def svc():
    e=create_engine('sqlite://');Base.metadata.create_all(e)
    with Session(e) as s:
        s.add(Policy(id=1));s.commit();yield ConnectService(s)
    e.dispose()
@pytest.mark.parametrize('bad',['https://example.com','example.com/path','example.com:443','127.0.0.1','x','-bad.com','foo..com','evil.com@other.com','☃.com'])
def test_invalid_domain(bad):
    with pytest.raises(HTTPException):domain_name(bad)
def test_pending_private_then_active(svc):
    r=svc.create(W,' Example.COM ','Studio');assert r['domain']=='example.com' and len(r['challenge'])==64
    assert svc.list(OTHER)==[]
    with pytest.raises(HTTPException) as e:svc.public(r['id'])
    assert e.value.status_code==404
    svc.review(ADMIN,r['id'],'approve','TXT independently verified')
    assert svc.public(r['id'])=={'recipient':W,'domain':'example.com','label':'Studio'}
    with pytest.raises(HTTPException):svc.disable(OTHER,r['id'])
    svc.disable(W,r['id'])
    with pytest.raises(HTTPException):svc.public(r['id'])
    with pytest.raises(HTTPException):svc.review(ADMIN,r['id'],'approve','Cannot reopen')
def test_reject_revoke_and_no_empty_reason(svc):
    r=svc.create(W,'example.com','Studio');id=r['id']
    with pytest.raises(HTTPException):svc.review(ADMIN,id,'approve','   ')
    svc.review(ADMIN,id,'reject','TXT absent')
    with pytest.raises(HTTPException):svc.public(id)
    r=svc.create(W,'example.com','Studio');svc.review(ADMIN,r['id'],'approve','TXT present');svc.review(ADMIN,r['id'],'revoke','Domain transferred')
    with pytest.raises(HTTPException):svc.public(r['id'])
def test_limit_and_unique_challenges(svc):
    rows=[svc.create(W,'example.com','Studio') for _ in range(10)]
    assert len({r['challenge'] for r in rows})==10
    svc.disable(W,rows[0]['id'])
    with pytest.raises(HTTPException) as e:svc.create(W,'example.org','New')
    assert e.value.status_code==429
    assert len(svc.list(W))==10
    assert svc.create(OTHER,'example.org','Other')['owner']==OTHER
def test_migration_from_commerce(tmp_path):
    from alembic import command
    from alembic.autogenerate import compare_metadata
    from alembic.migration import MigrationContext
    from app.deploy import migration_config,migrate
    e=create_engine(f'sqlite:///{tmp_path}/upgrade.db')
    with e.begin() as c:
        cfg=migration_config();cfg.attributes['connection']=c;command.upgrade(cfg,'0004_commerce')
    with Session(e) as s:s.add(User(wallet=W));s.commit()
    migrate(e)
    with e.connect() as c:assert not compare_metadata(MigrationContext.configure(c,opts={'compare_type':True}),Base.metadata)
    with Session(e) as s:assert s.get(User,W)
