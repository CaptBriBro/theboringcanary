import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine,select
from sqlalchemy.orm import Session
from app.db import Base
from app.models import Policy,SessionToken,Challenge
from app.session_control import revoke_all,digest
A='0x'+'11'*20;B='0x'+'22'*20
@pytest.fixture
def s(tmp_path):
    engine=create_engine(f'sqlite:///{tmp_path}/sessions.db');Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(Policy(id=1));db.add_all([SessionToken(digest=digest(token),wallet=w,expires=e) for token,w,e in [('a',A,200),('a2',A,200),('a_old',A,50),('b',B,200)]])
        db.add_all([Challenge(nonce=w,wallet=w,message='fixture',expires=200) for w in (A,B)]);db.commit();yield db

def test_wallet_scoped(s):
    assert revoke_all(s,A,'a',100)=={'revoked_sessions':3}
    assert [x.wallet for x in s.scalars(select(SessionToken))]==[B]
    assert [x.wallet for x in s.scalars(select(Challenge))]==[B]
@pytest.mark.parametrize('token',['b','a_old','invalid'])
def test_deny(s,token):
    with pytest.raises(HTTPException) as e:revoke_all(s,A,token,100)
    assert e.value.status_code==401;s.rollback();assert len(list(s.scalars(select(SessionToken))))==4

def test_replay(s):
    revoke_all(s,A,'a',100)
    with pytest.raises(HTTPException):revoke_all(s,A,'a',100)

def test_exact_expiry(s):
    with pytest.raises(HTTPException):revoke_all(s,A,'a',200)
