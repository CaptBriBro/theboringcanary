import secrets,time,re
from fastapi import HTTPException,Depends,Header,Request
from sqlalchemy import delete,select
from sqlalchemy.orm import Session
from eth_account import Account
from eth_account.messages import encode_defunct
from .db import db
from .models import Challenge,SessionToken,User
from .config import settings
from .locking import lock_writes
from .session_control import digest

def address(value:str)->str:
    if not re.fullmatch(r'0x[0-9a-fA-F]{40}',value): raise HTTPException(422,'Invalid EVM address')
    return value.lower()
def verify(wallet,message,signature):
    try: return Account.recover_message(encode_defunct(text=message),signature=signature).lower()==wallet
    except Exception: return False
class AuthService:
    def __init__(self,s): self.s=s
    def challenge(self,wallet):
        wallet=address(wallet); lock_writes(self.s); nonce=secrets.token_hex(24); expires=int(time.time())+300
        message=f'theboringcanary login\nOrigin: {settings.app_origin}\nWallet: {wallet}\nChain: {settings.evm_chain_id}\nNonce: {nonce}\nExpires: {expires}'
        self.s.add(Challenge(nonce=nonce,wallet=wallet,message=message,expires=expires)); self.s.commit(); return {'nonce':nonce,'message':message}
    def login(self,nonce,signature):
        c=self.s.get(Challenge,nonce)
        if not c or c.expires<=int(time.time()) or not verify(c.wallet,c.message,signature): raise HTTPException(401,'Invalid challenge')
        wallet=c.wallet
        lock_writes(self.s)
        if self.s.execute(delete(Challenge).where(Challenge.nonce==nonce, Challenge.expires>int(time.time()))).rowcount!=1: raise HTTPException(401,'Challenge consumed')
        if not self.s.get(User,wallet):
            from .operations.policy import OperationsService
            OperationsService(self.s).require('registrations')
            self.s.add(User(wallet=wallet))
        token=secrets.token_urlsafe(32); self.s.add(SessionToken(digest=digest(token),wallet=wallet,expires=int(time.time())+3600)); self.s.commit(); return {'token':token,'wallet':wallet,'admin':wallet==settings.admin_wallet.lower()}
def current(authorization:str=Header(default=''),s:Session=Depends(db)):
    if not authorization.startswith('Bearer '): raise HTTPException(401,'Sign in required')
    t=s.get(SessionToken,digest(authorization[7:]))
    if not t or t.expires<=int(time.time()): raise HTTPException(401,'Session expired')
    return t.wallet
def admin(request:Request,wallet=Depends(current)):
    if not settings.admin_wallet or wallet!=settings.admin_wallet.lower(): raise HTTPException(403,'Admin only')
    request.state.admin_authorized=True
    return wallet
