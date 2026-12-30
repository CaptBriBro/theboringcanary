import time,uuid,base64,re
from contextlib import asynccontextmanager
from fastapi import APIRouter,Depends,HTTPException,Query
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
router=APIRouter(tags=["wall"])
@router.get('/wall')
def wall(s=Depends(db)):
    # Metadata only: avoid loading base64 or issuing one query per artwork/order.
    orders=list(s.scalars(select(Order).where((Order.status=='paid')|((Order.status=='reserved')&(Order.expires>int(time.time()))))))
    grouped={o.id:[] for o in orders}
    rows=s.execute(select(Artwork.id,Artwork.order_id,Artwork.title,Artwork.owner,StudioPlacement.x,StudioPlacement.y,StudioPlacement.w,StudioPlacement.h).join(Order,Order.id==Artwork.order_id).outerjoin(StudioPlacement,StudioPlacement.artwork_id==Artwork.id).where(Artwork.approved==True,Order.status=='paid',(StudioPlacement.artwork_id.is_(None)|(StudioPlacement.status=='published'))))
    lookup={o.id:o for o in orders}
    for a in rows:
        o=lookup.get(a.order_id)
        if o: grouped[o.id].append({'id':a.id,'title':a.title,'owner':a.owner,**{k:getattr(a,k) if getattr(a,k) is not None else getattr(o,k) for k in ('x','y','w','h')}})
    return [{'id':o.id,'x':o.x,'y':o.y,'w':o.w,'h':o.h,'status':o.status,'artworks':grouped[o.id]} for o in orders]
@router.get('/wall/suggestions')
def suggestions(budget_units:int=Query(ge=1,le=1_000_000_000_000),s=Depends(db)):
    from ..wall_explore import WallDiscovery
    return WallDiscovery(s).budget(budget_units)
@router.post('/wall/quote')
def quote(b:Rectangle,s=Depends(db)): return {'amount':WallService(s).quote(**b.model_dump())}
@router.post('/wall/reserve')
def reserve(b:Rectangle,w=Depends(current),s=Depends(db)): return WallService(s).reserve(w,**b.model_dump())
@router.post('/wall/orders/{id}/confirm')
def confirm(id:str,b:Payment,w=Depends(current),s=Depends(db)):
    from ..checkout import CheckoutService
    return CheckoutService(s).confirm(id,w,b.tx_hash)
@router.get('/orders')
def orders(w=Depends(current),s=Depends(db)):
    from ..checkout import CheckoutService
    return CheckoutService(s).list(w)
