"""Optional registered launcher directory. No origin attestation or message access."""
import re,secrets,time
from sqlalchemy import select,func
from fastapi import HTTPException
from ..models import PartnerIntegration
from ..locking import lock_writes

DOMAIN_LABEL=re.compile(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\Z')
ID=re.compile(r'[0-9a-f]{32}\Z')
def domain_name(raw):
    value=raw.strip().lower()
    parts=value.split('.')
    if len(value)>253 or len(parts)<2 or not all(DOMAIN_LABEL.fullmatch(p) for p in parts) or not re.fullmatch(r'[a-z][a-z0-9-]{1,62}',parts[-1]):
        raise HTTPException(422,'Enter an ASCII domain name without scheme, path or port')
    return value

class ConnectService:
    def __init__(self,s):self.s=s
    def private(self,r):
        return {k:getattr(r,k) for k in ('id','owner','domain','label','challenge','status','created','updated','reviewer','reason')}
    def create(self,owner,domain,label):
        domain=domain_name(domain); label=label.strip()
        if not 1<=len(label)<=60 or any(ord(c)<32 or ord(c)==127 for c in label):raise HTTPException(422,'Invalid label')
        lock_writes(self.s)
        n=self.s.scalar(select(func.count()).select_from(PartnerIntegration).where(PartnerIntegration.owner==owner))
        from ..config import settings
        if settings.saas_limits_enabled:
            from ..saas.service import SaaSService
            active=self.s.scalar(select(func.count()).select_from(PartnerIntegration).where(PartnerIntegration.owner==owner,PartnerIntegration.status.in_(['active','pending'])))
            if active>=SaaSService(self.s).entitlement(owner)['sites'] or n>=100:raise HTTPException(429,'Integration plan or history limit reached')
        elif n>=10:raise HTTPException(429,'Integration limit reached; contact administrator')
        now=int(time.time()); r=PartnerIntegration(id=secrets.token_hex(16),owner=owner,domain=domain,label=label,challenge=secrets.token_hex(32),status='pending',created=now,updated=now)
        self.s.add(r); self.s.commit();return self.private(r)
    def list(self,owner=None,offset=0,limit=50):
        q=select(PartnerIntegration)
        if owner is not None:q=q.where(PartnerIntegration.owner==owner)
        return [self.private(r) for r in self.s.scalars(q.order_by(PartnerIntegration.created.desc(),PartnerIntegration.id).offset(offset).limit(limit))]
    def row(self,id):
        if not ID.fullmatch(id):raise HTTPException(404,'Integration unavailable')
        r=self.s.get(PartnerIntegration,id,populate_existing=True)
        if not r:raise HTTPException(404,'Integration unavailable')
        return r
    def public(self,id):
        r=self.row(id)
        if r.status!='active':raise HTTPException(404,'Integration unavailable')
        return {'recipient':r.owner,'domain':r.domain,'label':r.label}
    def disable(self,owner,id):
        lock_writes(self.s);r=self.row(id)
        if r.owner!=owner:raise HTTPException(404,'Integration unavailable')
        if r.status not in ('active','pending'):raise HTTPException(409,'Integration is closed')
        r.status='disabled';r.updated=int(time.time());self.s.commit();return self.private(r)
    def review(self,actor,id,decision,reason):
        reason=reason.strip()
        if not 3<=len(reason)<=500:raise HTTPException(422,'Review reason required')
        lock_writes(self.s);r=self.row(id)
        allowed={'approve':('pending','active'),'reject':('pending','rejected'),'revoke':('active','revoked')}
        if decision not in allowed or r.status!=allowed[decision][0]:raise HTTPException(409,'Invalid integration transition')
        r.status=allowed[decision][1];r.reviewer=actor;r.reason=reason;r.updated=int(time.time());self.s.commit();return self.private(r)
