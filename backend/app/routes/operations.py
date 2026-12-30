import time
from fastapi import APIRouter,Depends,Request,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,func,text
from starlette.concurrency import run_in_threadpool
from ..db import db,Session
from ..security import admin,current
from ..config import settings
from ..models import GenerationJob,GenerationRequest,PaymentWatch,WorkerPulse
from ..schemas import Payment
from ..operations.policy import OperationsService,PolicyInput
from ..operations.generation import GenerationQueue
from ..operations.payment_watch import PaymentMonitor
router=APIRouter(tags=['operations'])
class Reason(BaseModel):reason:str=Field(min_length=8,max_length=250)
@router.get('/admin/operations')
def overview(w=Depends(admin),s=Depends(db)):
    now=int(time.time());day=now-now%86400
    return {'policy':OperationsService(s).read(),'generation_counts':dict(s.execute(select(GenerationJob.status,func.count()).group_by(GenerationJob.status)).all()),'estimated_committed_usd_micros':GenerationQueue(s).budget_used(day),'payments_configured':settings.payments_enabled,'ai_configured':bool(settings.openai_api_key and settings.image_model),'storage_backend':settings.storage_backend,'redis_configured':bool(settings.redis_url),'rpc_configured':bool(settings.rpc_url),'workers':[{'name':p.name,'updated':p.updated,'status':p.status,'age_seconds':max(0,now-p.updated)} for p in s.scalars(select(WorkerPulse))]}
@router.patch('/admin/operations')
def update(b:PolicyInput,w=Depends(admin),s=Depends(db)):return OperationsService(s).update(b,w)
@router.get('/admin/operations/events')
def events(w=Depends(admin),s=Depends(db)):return OperationsService(s).events()
@router.get('/admin/operations/generations')
def jobs(w=Depends(admin),s=Depends(db)):return GenerationQueue(s).list()
@router.post('/admin/operations/generations/{id}/refund')
def refund(id:str,b:Reason,w=Depends(admin),s=Depends(db)):return GenerationQueue(s).refund(id,w,b.reason)
@router.get('/admin/operations/payments')
def payment_watches(w=Depends(admin),s=Depends(db)):return PaymentMonitor(s).list()
@router.post('/wall/orders/{id}/watch')
def watch(id:str,b:Payment,w=Depends(current),s=Depends(db)):return PaymentMonitor(s).register(id,w,b.tx_hash.lower())
@router.get('/wall/payment-watches')
def my_watches(w=Depends(current),s=Depends(db)):return PaymentMonitor(s).list(w)
@router.get('/studio/jobs/{id}')
def job(id:str,w=Depends(current),s=Depends(db)):return GenerationQueue(s).get(id,w)
@router.get('/studio/jobs')
def my_jobs(order_id:str|None=None,w=Depends(current),s=Depends(db)):return GenerationQueue(s).list(w,order_id)
@router.post('/studio/jobs/{id}/cancel')
def cancel(id:str,w=Depends(current),s=Depends(db)):return GenerationQueue(s).cancel(id,w)
