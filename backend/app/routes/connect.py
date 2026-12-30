from typing import Literal
from fastapi import APIRouter,Depends,Query,Response
from pydantic import BaseModel,Field,ConfigDict
from ..db import db
from ..security import current,admin
from ..connect.service import ConnectService
router=APIRouter(tags=['connect'])
class Create(BaseModel):
    model_config=ConfigDict(extra='forbid')
    domain:str=Field(max_length=253)
    label:str=Field(min_length=1,max_length=60)
class Review(BaseModel):
    model_config=ConfigDict(extra='forbid')
    decision:Literal['approve','reject','revoke']
    reason:str=Field(min_length=3,max_length=500)
@router.get('/me/integrations')
def mine(w=Depends(current),s=Depends(db)):return ConnectService(s).list(w)
@router.post('/me/integrations')
def create(b:Create,w=Depends(current),s=Depends(db)):return ConnectService(s).create(w,b.domain,b.label)
@router.post('/me/integrations/{id}/disable')
def disable(id:str,w=Depends(current),s=Depends(db)):return ConnectService(s).disable(w,id)
@router.get('/admin/integrations')
def all_integrations(offset:int=Query(0,ge=0),w=Depends(admin),s=Depends(db)):return ConnectService(s).list(offset=offset)
@router.post('/admin/integrations/{id}/review')
def review(id:str,b:Review,w=Depends(admin),s=Depends(db)):return ConnectService(s).review(w,id,b.decision,b.reason)
@router.get('/public/integrations/{id}')
def public(id:str,response:Response,s=Depends(db)):
    response.headers['Cache-Control']='no-store'
    return ConnectService(s).public(id)
