import time,uuid,base64,re
from contextlib import asynccontextmanager
from fastapi import APIRouter,Depends,HTTPException,Header
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from sqlalchemy import select,delete,func
from sqlalchemy.exc import IntegrityError
from ..db import Base,engine,Session,db
from ..models import *
from ..security import AuthService,current,admin,address,verify
from ..services import MailService,WallService
from ..payments import PaymentVerifier
from ..config import settings
from ..schemas import *
router=APIRouter(tags=["auth"])
@router.post('/auth/challenge')
def challenge(b:Address,s=Depends(db)): return AuthService(s).challenge(b.wallet)
@router.post('/auth/verify')
def login(b:Login,s=Depends(db)): return AuthService(s).login(b.nonce,b.signature)
@router.get('/me')
def me(w=Depends(current),s=Depends(db)): return {'wallet':w,'usage':MailService(s).usage(w),'admin':w==settings.admin_wallet.lower()}

@router.post('/auth/logout',status_code=204)
def logout(w=Depends(current),authorization:str=Header(default=''),s=Depends(db)):
    from ..security import digest
    from fastapi.responses import Response
    s.execute(delete(SessionToken).where(SessionToken.digest==digest(authorization[7:])))
    s.commit(); return Response(status_code=204)

@router.post('/auth/logout-all')
def logout_all(w=Depends(current),authorization:str=Header(default=''),s=Depends(db)):
    from ..session_control import revoke_all
    return revoke_all(s,w,authorization[7:])
