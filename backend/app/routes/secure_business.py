from fastapi import APIRouter,Depends
from pydantic import BaseModel,ConfigDict,Field
from ..security import current
from ..db import db
from ..secure_business.service import SecureBusinessService
router=APIRouter(prefix='/me/business-mail',tags=['experimental business mail'])
class Strict(BaseModel):model_config=ConfigDict(extra='forbid',strict=True)
class Roster(Strict):
    workspace:str=Field(max_length=32);owner:str=Field(max_length=42);version:int=Field(ge=1);keys:dict[str,str]=Field(max_length=21)
class Publish(Strict):
    roster:Roster;signature:str=Field(pattern=r'^0x[0-9a-fA-F]{130}$')
class Envelope(Strict):
    id:str=Field(max_length=32);workspace:str=Field(max_length=32);version:int=Field(ge=1);peer:str=Field(max_length=42);sender:str=Field(max_length=42);ciphertext:str=Field(max_length=6000);wraps:dict[str,str]=Field(max_length=22);key_hash:str=Field(max_length=64);signature:str=Field(pattern=r'^0x[0-9a-fA-F]{130}$')
@router.get('/{id}/draft')
def draft(id:str,w=Depends(current),s=Depends(db)):return SecureBusinessService(s).draft(w,id)
@router.post('/{id}/roster')
def publish(id:str,b:Publish,w=Depends(current),s=Depends(db)):return SecureBusinessService(s).publish(w,id,b.roster.model_dump(),b.signature)
@router.get('/{id}/directory')
def directory(id:str,w=Depends(current),s=Depends(db)):return SecureBusinessService(s).directory(w,id)
@router.get('/{id}/messages')
def messages(id:str,peer:str|None=None,offset:int=0,limit:int=20,w=Depends(current),s=Depends(db)):return SecureBusinessService(s).messages(w,id,peer,offset,limit)
@router.post('/{id}/messages')
def send(id:str,b:Envelope,w=Depends(current),s=Depends(db)):return SecureBusinessService(s).send(w,id,b.model_dump())
@router.delete('/{id}/messages/{mid}')
def purge(id:str,mid:str,w=Depends(current),s=Depends(db)):return SecureBusinessService(s).purge(w,id,mid)
