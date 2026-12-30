from typing import Literal
from fastapi import APIRouter,Depends
from pydantic import BaseModel,Field,ConfigDict
from ..db import db
from ..security import current
from ..business.service import BusinessService
router=APIRouter(prefix='/me/business',tags=['business'])
class Strict(BaseModel):model_config=ConfigDict(extra='forbid')
class Create(Strict):name:str=Field(min_length=1,max_length=80)
class Invite(Strict):wallet:str=Field(max_length=42);role:Literal['manager','operator']
class Respond(Strict):accept:bool
class Share(Strict):peer:str=Field(max_length=42);confirm_share:Literal[True]
class Assign(Strict):wallet:str|None=Field(max_length=42)
class Status(Strict):status:Literal['open','closed']
@router.get('')
def list_workspaces(w=Depends(current),s=Depends(db)):return BusinessService(s).list(w)
@router.post('')
def create(b:Create,w=Depends(current),s=Depends(db)):return BusinessService(s).create(w,b.name)
@router.get('/{id}/members')
def members(id:str,w=Depends(current),s=Depends(db)):return BusinessService(s).members(w,id)
@router.post('/{id}/members')
def invite(id:str,b:Invite,w=Depends(current),s=Depends(db)):return BusinessService(s).invite(w,id,b.wallet,b.role)
@router.post('/{id}/respond')
def respond(id:str,b:Respond,w=Depends(current),s=Depends(db)):return BusinessService(s).respond(w,id,b.accept)
@router.delete('/{id}/members/{wallet}')
def revoke(id:str,wallet:str,w=Depends(current),s=Depends(db)):return BusinessService(s).revoke(w,id,wallet)
@router.post('/{id}/leave')
def leave(id:str,w=Depends(current),s=Depends(db)):return BusinessService(s).leave(w,id)
@router.get('/{id}/tickets')
def tickets(id:str,w=Depends(current),s=Depends(db)):return BusinessService(s).tickets(w,id)
@router.post('/{id}/tickets')
def share(id:str,b:Share,w=Depends(current),s=Depends(db)):return BusinessService(s).share(w,id,b.peer)
@router.patch('/{id}/tickets/{tid}/assign')
def assign(id:str,tid:str,b:Assign,w=Depends(current),s=Depends(db)):return BusinessService(s).assign(w,id,tid,b.wallet)
@router.patch('/{id}/tickets/{tid}/status')
def status(id:str,tid:str,b:Status,w=Depends(current),s=Depends(db)):return BusinessService(s).status(w,id,tid,b.status)
@router.delete('/{id}/tickets/{tid}')
def remove(id:str,tid:str,w=Depends(current),s=Depends(db)):return BusinessService(s).remove(w,id,tid)
