from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field,ConfigDict
from ..db import db
from ..security import current,admin
from ..schemas import Payment
from ..commerce.service import CreditShop,RefundRegistry
from ..operations.payment_watch import PaymentMonitor
from ..models import CreditPurchase,User
router=APIRouter(tags=['commerce'])
class PurchaseBody(BaseModel):
    model_config=ConfigDict(extra='forbid')
    package:str=Field(max_length=24)
    request_key:str=Field(pattern=r'^[A-Za-z0-9_-]{16,64}$')
@router.get('/studio/credits/catalog')
def catalog(s=Depends(db)):return CreditShop(s).catalog()
@router.get('/studio/credits/purchases')
def purchases(w=Depends(current),s=Depends(db)):
    u=s.get(User,w)
    return {'balance':u.credits if u else 0,'purchases':CreditShop(s).list(w)}
@router.post('/studio/credits/purchases')
def reserve(b:PurchaseBody,w=Depends(current),s=Depends(db)):return CreditShop(s).reserve(w,b.package,b.request_key)
@router.post('/studio/credits/purchases/{id}/confirm')
def confirm(id:str,b:Payment,w=Depends(current),s=Depends(db)):return CreditShop(s).confirm(id,w,b.tx_hash)
@router.post('/studio/credits/purchases/{id}/watch')
def watch(id:str,b:Payment,w=Depends(current),s=Depends(db)):
    if not s.get(CreditPurchase,id):raise HTTPException(404,'Purchase not found')
    return PaymentMonitor(s).register(id,w,b.tx_hash.lower())
@router.get('/admin/commerce/credit-reviews')
def reviews(w=Depends(admin),s=Depends(db)):return CreditShop(s).reviews()
@router.get('/admin/commerce/refunds/{id}')
def get_refund(id:str,w=Depends(admin),s=Depends(db)):return RefundRegistry(s).get(id)
@router.post('/admin/commerce/refunds/{id}')
def record_refund(id:str,b:Payment,w=Depends(admin),s=Depends(db)):return RefundRegistry(s).record(id,w,b.tx_hash)

from .finance import period
from ..commerce.report import CommerceReport
from fastapi.responses import Response
@router.get('/admin/commerce/finance')
def finance(p=Depends(period),w=Depends(admin),s=Depends(db)):return CommerceReport(s).report(p)
@router.get('/admin/commerce/finance.csv')
def finance_csv(p=Depends(period),w=Depends(admin),s=Depends(db)):
    return Response(CommerceReport(s).export(p),media_type='text/csv',headers={'Content-Disposition':'attachment; filename="canary-commerce.csv"','Cache-Control':'no-store'})
