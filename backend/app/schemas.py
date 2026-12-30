from pydantic import BaseModel,Field
class Login(BaseModel): nonce:str=Field(min_length=1,max_length=64); signature:str=Field(min_length=1,max_length=200)
class Address(BaseModel): wallet:str=Field(min_length=42,max_length=42)
class ContactInput(Address): alias:str=Field(min_length=1,max_length=100)
class KeyInput(BaseModel): public_key:str=Field(max_length=100); signature:str=Field(max_length=200)
class SendInput(BaseModel): recipient:str; envelope:str=Field(max_length=12000)
class Rectangle(BaseModel): x:int; y:int; w:int; h:int
class Payment(BaseModel): tx_hash:str=Field(pattern=r'^0x[0-9a-fA-F]{64}$')
class Limits(BaseModel): daily:int=Field(ge=0,le=100000); monthly:int=Field(ge=0,le=1000000); storage:int=Field(ge=0,le=1000000000); base_units:int=Field(ge=1,le=1000000); top_multiplier:int=Field(ge=1,le=50); minimum_units:int=Field(ge=0,le=1000000000)
class Bulk(BaseModel): ids:list[int]=Field(max_length=500)
class Override(BaseModel): daily:int|None=Field(default=None,ge=0); monthly:int|None=Field(default=None,ge=0); storage:int|None=Field(default=None,ge=0)
class ArtInput(BaseModel): prompt:str=Field(min_length=1,max_length=1000); title:str=Field(min_length=1,max_length=100); caption:str=Field(max_length=280)

class PendingInput(BaseModel):
    recipient:str
    sender_box:str=Field(max_length=5868)
class ReleaseInput(BaseModel):
    recipient_box:str=Field(max_length=5868)
class PendingLimits(BaseModel):
    enabled:bool
    retention_days:int=Field(ge=1,le=365)
    max_outgoing:int=Field(ge=0,le=10000)
    max_incoming:int=Field(ge=0,le=10000)
    per_pair_daily:int=Field(ge=0,le=1000)

class OfflineMailInput(BaseModel):
    recipient:str
    envelope:str=Field(max_length=14000)
