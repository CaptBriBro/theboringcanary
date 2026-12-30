from fastapi import APIRouter,Depends
from pydantic import BaseModel,Field,ConfigDict
from typing import Literal
from ..db import db
from ..security import current,admin
from ..schemas import Payment
from ..saas.service import SaaSService
from ..operations.payment_watch import PaymentMonitor
from ..models import SaaSPurchase
from fastapi import HTTPException
router=APIRouter(tags=['saas'])
class Purchase(BaseModel):
    model_config=ConfigDict(extra='forbid')
    plan:Literal['creator','business','pro']
    days:Literal[30,365]
    request_key:str=Field(pattern=r'^[A-Za-z0-9_-]{16,64}$')
class PlanEdit(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    monthly:int=Field(ge=1000000,le=100000000000)
    annual:int=Field(ge=1000000,le=100000000000)
    sites:int=Field(ge=1,le=30)
    seats:int=Field(ge=1,le=21)
    enabled:bool
@router.get('/saas/catalog')
def catalog(s=Depends(db)):return SaaSService(s).catalog()
@router.get('/saas/purchases')
def purchases(w=Depends(current),s=Depends(db)):
    svc=SaaSService(s);return {'entitlement':svc.entitlement(w),'purchases':svc.list(w)}
@router.post('/saas/purchases')
def reserve(b:Purchase,w=Depends(current),s=Depends(db)):return SaaSService(s).reserve(w,b.plan,b.days,b.request_key)
@router.post('/saas/purchases/{id}/confirm')
def confirm(id:str,b:Payment,w=Depends(current),s=Depends(db)):return SaaSService(s).confirm(id,w,b.tx_hash)
@router.post('/saas/purchases/{id}/watch')
def watch(id:str,b:Payment,w=Depends(current),s=Depends(db)):
    if not s.get(SaaSPurchase,id):raise HTTPException(404,'Purchase unavailable')
    return PaymentMonitor(s).register(id,w,b.tx_hash.lower())
@router.get('/admin/saas')
def report(w=Depends(admin),s=Depends(db)):
    svc=SaaSService(s);return {'catalog':svc.catalog(),**svc.report()}
@router.patch('/admin/saas/plans/{id}')
def edit(id:str,b:PlanEdit,w=Depends(admin),s=Depends(db)):return SaaSService(s).configure(w,id,**b.model_dump())
