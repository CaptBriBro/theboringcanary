"""Wallet-scoped revocation, with the same write lock as login."""
import hashlib
import time
from fastapi import HTTPException
from sqlalchemy import delete, select
from .locking import lock_writes
from .models import Challenge, SessionToken

def digest(token):return hashlib.sha256(token.encode()).hexdigest()

def revoke_all(s,wallet,token,now=None):
    lock_writes(s)
    now=int(time.time()) if now is None else now
    # Recheck after the lock: auth may have been revoked since dependency evaluation.
    current=s.execute(select(SessionToken).where(SessionToken.digest==digest(token)).execution_options(populate_existing=True)).scalar_one_or_none()
    if not current or current.wallet!=wallet or current.expires<=now:
        raise HTTPException(401,'Session expired')
    count=s.execute(delete(SessionToken).where(SessionToken.wallet==wallet)).rowcount
    s.execute(delete(Challenge).where(Challenge.wallet==wallet))
    s.commit()
    return {'revoked_sessions':count}
