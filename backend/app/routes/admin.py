import time,uuid,base64,re
from contextlib import asynccontextmanager
from fastapi import APIRouter,Depends,HTTPException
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
router=APIRouter(tags=["admin"])
@router.get('/admin/settings')
def settings_read(w=Depends(admin),s=Depends(db)): return s.get(Policy,1)
@router.patch('/admin/settings')
def settings_write(b:Limits,w=Depends(admin),s=Depends(db)):
    WallService(s).lock(); p=s.get(Policy,1)
    for k,v in b.model_dump().items(): setattr(p,k,v)
    s.commit(); return p
@router.get('/admin/users')
def users(w=Depends(admin),s=Depends(db)): return [{'wallet':u.wallet,'usage':MailService(s).usage(u.wallet),'daily':u.daily,'monthly':u.monthly,'storage':u.storage} for u in s.scalars(select(User))]
@router.patch('/admin/users/{wallet}')
def override(wallet:str,b:Override,w=Depends(admin),s=Depends(db)):
    WallService(s).lock(); u=s.get(User,address(wallet))
    if not u: raise HTTPException(404,'Unknown wallet')
    for k,v in b.model_dump().items(): setattr(u,k,v)
    s.commit(); return {'ok':True}
@router.get('/admin/review')
def review(w=Depends(admin),s=Depends(db)):
    return [dict(r._mapping) for r in s.execute(select(Artwork.id,Artwork.owner,Artwork.title,Artwork.caption).join(StudioPlacement,StudioPlacement.artwork_id==Artwork.id).where(StudioPlacement.status=='review'))]
@router.post('/admin/review/{id}/approve')
def approve(id:str,w=Depends(admin),s=Depends(db)):
    from ..studio import StudioService
    StudioService(s).approve(id); return {'ok':True}

@router.get('/admin/overview')
def overview(w=Depends(admin),s=Depends(db)):
    count=lambda model: s.scalar(select(func.count()).select_from(model))
    paid=s.scalar(select(func.count()).select_from(Cell).join(Order,Order.id==Cell.order_id).where(Order.status=='paid'))
    return {'wallets':count(User),'messages':count(Message),'pending_messages':s.scalar(select(func.count()).select_from(PendingMail).where(PendingMail.expires>int(time.time()))),'sold_pixels':paid*100,'pending_art':s.scalar(select(func.count()).select_from(StudioPlacement).where(StudioPlacement.status=='review'))}

@router.post('/admin/cleanup')
def cleanup(w=Depends(admin),s=Depends(db)):
    from ..maintenance import MaintenanceService
    return MaintenanceService(s).cleanup()

@router.get('/admin/payments/review')
def payment_reviews(w=Depends(admin),s=Depends(db)):
    from ..checkout import CheckoutService
    return CheckoutService(s).reviews()

@router.post('/admin/review/{id}/reject')
def reject_art(id:str,w=Depends(admin),s=Depends(db)):
    from ..studio import StudioService
    StudioService(s).reject(id); return {'ok':True}

@router.get('/admin/mail/pending-policy')
def pending_policy(w=Depends(admin),s=Depends(db)):
    return MailService(s).pending_policy()

@router.patch('/admin/mail/pending-policy')
def update_pending_policy(b:PendingLimits,w=Depends(admin),s=Depends(db)):
    service=MailService(s); service.lock(); policy=service.pending_policy()
    for key,value in b.model_dump().items(): setattr(policy,key,value)
    s.commit(); return policy
