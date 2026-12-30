import json,time
from fastapi import HTTPException
from pydantic import BaseModel,Field,ConfigDict
from sqlalchemy import select
from ..models import OperationsPolicy,OperationsEvent
from ..locking import lock_writes

class PolicyInput(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    revision:int=Field(ge=0)
    maintenance:bool
    registrations:bool
    generation:bool
    checkout:bool
    messaging:bool
    ai_budget_units:int=Field(ge=0,le=1_000_000_000_000)
    ai_estimate_units:int=Field(ge=1,le=100_000_000)

FIELDS=tuple(PolicyInput.model_fields)

def audit(s,actor,action,details):
    s.add(OperationsEvent(actor=actor,action=action,details=json.dumps(details,separators=(',',':')),created=int(time.time())))

class OperationsService:
    def __init__(self,s): self.s=s
    def policy(self):
        p=self.s.get(OperationsPolicy,1,populate_existing=True)
        if p is None:
            # Old unit-test fixtures may omit the singleton; live startup seeds it.
            from ..config import settings
            if settings.environment=='production': raise HTTPException(503,'Operations policy missing')
            return OperationsPolicy(id=1,revision=0,maintenance=False,registrations=True,generation=True,checkout=True,messaging=True,ai_budget_units=10_000_000,ai_estimate_units=100_000)
        return p
    def require(self,feature):
        p=self.policy()
        if p.maintenance or not getattr(p,feature): raise HTTPException(503,'This operation is temporarily paused')
        return p
    def read(self):
        p=self.policy(); return {k:getattr(p,k) for k in FIELDS}
    def update(self,body,actor):
        lock_writes(self.s); p=self.s.get(OperationsPolicy,1,populate_existing=True)
        if not p or p.revision!=body.revision: raise HTTPException(409,'Settings changed; reload before saving')
        before=self.read()
        for k,v in body.model_dump(exclude={'revision'}).items(): setattr(p,k,v)
        p.revision+=1; after={k:getattr(p,k) for k in FIELDS}
        audit(self.s,actor,'policy_update',{'before':before,'after':after}); self.s.commit(); return after
    def events(self):
        return [{'id':e.id,'actor':e.actor,'action':e.action,'details':json.loads(e.details),'created':e.created} for e in self.s.scalars(select(OperationsEvent).order_by(OperationsEvent.id.desc()).limit(100))]
