from typing import Literal
from fastapi import APIRouter,Depends,Query
from pydantic import BaseModel,Field,ConfigDict
from ..db import db
from ..security import admin,current
from ..moderation.service import ModerationService,ReconciliationJournal

router=APIRouter(tags=['moderation'])
class ReportBody(BaseModel):
    model_config=ConfigDict(extra='forbid')
    category:Literal['spam','fraud','harassment','sexual','violence','copyright','other']
    details:str=Field(default='',max_length=1000)
class ReasonBody(BaseModel):
    model_config=ConfigDict(extra='forbid')
    reason:str=Field(min_length=3,max_length=1000)
class DecisionBody(ReasonBody):
    decision:Literal['dismiss','remove']
@router.post('/art/{id}/report')
def report(id:str,b:ReportBody,w=Depends(current),s=Depends(db)):
    return ModerationService(s).report(id,w,b.category,b.details)
@router.get('/admin/reports')
def reports(status:Literal['open','dismissed','removed']='open',offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),w=Depends(admin),s=Depends(db)):
    return ModerationService(s).list(status,offset,limit)
@router.post('/admin/reports/{id}/resolve')
def resolve(id:str,b:DecisionBody,w=Depends(admin),s=Depends(db)):
    return ModerationService(s).resolve(id,w,b.decision,b.reason)
@router.post('/admin/art/{id}/remove')
def remove(id:str,b:ReasonBody,w=Depends(admin),s=Depends(db)):
    return ModerationService(s).hide(id,w,b.reason)
@router.get('/admin/payments/review/{id}/notes')
def notes(id:str,offset:int=Query(0,ge=0),w=Depends(admin),s=Depends(db)):
    return ReconciliationJournal(s).list(id,offset)
@router.post('/admin/payments/review/{id}/notes')
def add_note(id:str,b:ReasonBody,w=Depends(admin),s=Depends(db)):
    return ReconciliationJournal(s).add(id,w,b.reason)
