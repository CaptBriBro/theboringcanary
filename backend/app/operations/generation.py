"""Persistent, at-most-one automatic provider attempt per request. No blind retries."""
import hashlib,json,time,uuid
from fastapi import HTTPException
from sqlalchemy import select,func
from ..models import GenerationJob,GenerationRequest,User,Artwork,StudioPlacement,Order
from ..locking import lock_writes
from ..studio_geometry import Rect
from ..storage.service import MediaService
from ..storage.processing import ImageProcessor
from ..ai import ImageService
from ..config import settings
from .policy import OperationsService,audit

class GenerationQueue:
    def __init__(self,s,provider_factory=ImageService,clock=time.time):
        self.s=s; self.provider_factory=provider_factory; self.clock=clock
    def now(self): return int(self.clock())
    @staticmethod
    def view(r,j):
        return {'id':r.id,'order_id':r.order_id,'status':j.status,'artwork_id':j.artwork_id,'created':r.created,'started':r.started,'finished':r.finished,'refunded':r.refunded,'error_code':r.error_code,'estimated_usd_micros':r.estimate_units}
    def get(self,id,wallet):
        r=self.s.get(GenerationRequest,id)
        if not r or r.owner!=wallet: raise HTTPException(404,'Generation not found')
        return self.view(r,self.s.get(GenerationJob,id))
    def list(self,wallet=None,order=None):
        q=select(GenerationRequest,GenerationJob).join(GenerationJob,GenerationJob.id==GenerationRequest.id)
        if wallet is not None: q=q.where(GenerationRequest.owner==wallet)
        if order is not None: q=q.where(GenerationRequest.order_id==order)
        return [{**self.view(r,j),**({'owner':r.owner} if wallet is None else {})} for r,j in self.s.execute(q.order_by(GenerationRequest.created.desc(),GenerationRequest.id).limit(100))]
    def enqueue(self,order_id,wallet,b,key):
        lock_writes(self.s)
        payload=b.model_dump(); fingerprint=hashlib.sha256(json.dumps([order_id,payload],sort_keys=True,ensure_ascii=False).encode()).hexdigest()
        old=self.s.scalar(select(GenerationRequest).where(GenerationRequest.owner==wallet,GenerationRequest.request_key==key))
        if old:
            if old.fingerprint!=fingerprint: raise HTTPException(409,'Request key already used with different input')
            result=self.view(old,self.s.get(GenerationJob,old.id)); self.s.commit(); return result
        p=OperationsService(self.s).require('generation')
        # Configuration is checked without calling the external API.
        self.provider_factory()
        o=self.s.get(Order,order_id,populate_existing=True); u=self.s.get(User,wallet,populate_existing=True)
        if not o or o.owner!=wallet or o.status!='paid' or not u: raise HTTPException(404,'Paid space not found')
        if not Rect(o.x,o.y,o.w,o.h).contains(Rect(b.x,b.y,b.w,b.h)): raise HTTPException(422,'Rectangle outside purchased space')
        now=self.now();day=now-now%86400
        counts=select(func.count()).select_from(GenerationJob).where(GenerationJob.created>=day)
        if self.s.scalar(counts)>=settings.ai_daily_generations or self.s.scalar(counts.where(GenerationJob.owner==wallet))>=settings.ai_wallet_daily_generations: raise HTTPException(429,'Daily generation cap reached')
        active=select(func.count()).select_from(GenerationRequest).join(GenerationJob,GenerationJob.id==GenerationRequest.id).where(GenerationJob.status.in_(['queued','running']))
        if self.s.scalar(active)>=1000 or self.s.scalar(active.where(GenerationRequest.owner==wallet))>=5: raise HTTPException(429,'Generation queue full')
        existing=self.s.scalar(select(func.count()).select_from(Artwork).where(Artwork.order_id==order_id))
        if existing+self.s.scalar(active.where(GenerationRequest.order_id==order_id))>=settings.ai_max_drafts_per_order: raise HTTPException(429,'Artwork limit reached')
        if u.credits<1: raise HTTPException(429,'No AI credits')
        # Account for queued work from previous days plus today's started work.
        estimate=self.budget_used(day)
        if estimate+p.ai_estimate_units>p.ai_budget_units: raise HTTPException(429,'Estimated AI budget exhausted')
        MediaService(self.s).check_capacity(wallet,1)
        id=uuid.uuid4().hex; u.credits-=1
        j=GenerationJob(id=id,owner=wallet,created=now,status='queued'); self.s.add(j);self.s.flush()
        r=GenerationRequest(id=id,owner=wallet,order_id=order_id,request_key=key,fingerprint=fingerprint,estimate_units=p.ai_estimate_units,model=settings.image_model or 'test',created=now,**payload)
        self.s.add(r); self.s.commit(); return self.view(r,j)
    def budget_used(self,day):
        return self.s.scalar(select(func.coalesce(func.sum(GenerationRequest.estimate_units),0)).join(GenerationJob,GenerationJob.id==GenerationRequest.id).where((GenerationJob.status=='queued')|(GenerationRequest.started>=day)))
    def claim(self):
        lock_writes(self.s)
        p=OperationsService(self.s).policy()
        if p.maintenance or not p.generation: self.s.commit();return None
        now=self.now();day=now-now%86400
        spent=self.s.scalar(select(func.coalesce(func.sum(GenerationRequest.estimate_units),0)).where(GenerationRequest.started>=day))
        started=select(func.count()).select_from(GenerationRequest).where(GenerationRequest.started>=day)
        if self.s.scalar(started)>=settings.ai_daily_generations:self.s.commit();return None
        # Avoid blocking other users behind one wallet that has hit its daily execution cap.
        capped=select(GenerationRequest.owner).where(GenerationRequest.started>=day).group_by(GenerationRequest.owner).having(func.count()>=settings.ai_wallet_daily_generations)
        r=self.s.scalar(select(GenerationRequest).join(GenerationJob,GenerationJob.id==GenerationRequest.id).where(GenerationJob.status=='queued',GenerationRequest.model==(settings.image_model or 'test'),GenerationRequest.estimate_units<=p.ai_budget_units-spent,GenerationRequest.owner.not_in(capped)).order_by(GenerationRequest.created,GenerationRequest.id).limit(1))
        if not r or spent+r.estimate_units>p.ai_budget_units: self.s.commit();return None
        # Revalidate model/config before claim; queued work waits for operator if changed.
        self.provider_factory()
        j=self.s.get(GenerationJob,r.id); j.status='running';r.started=now
        result=(r.id,r.prompt);self.s.commit();return result
    def run_one(self):
        claim=self.claim()
        if not claim:return False
        id,prompt=claim
        try:
            image=ImageProcessor.encode(self.provider_factory().generate(prompt))
            self.finish(id,image)
        except Exception:
            self.s.rollback();lock_writes(self.s); j=self.s.get(GenerationJob,id,populate_existing=True); r=self.s.get(GenerationRequest,id,populate_existing=True)
            if j.status=='running':
                j.status='uncertain';r.error_code='provider_or_storage_error';r.finished=self.now();r.prompt=''
            self.s.commit()
        return True
    def finish(self,id,image):
        lock_writes(self.s);j=self.s.get(GenerationJob,id,populate_existing=True);r=self.s.get(GenerationRequest,id,populate_existing=True)
        if j.status!='running': self.s.rollback();return
        o=self.s.get(Order,r.order_id,populate_existing=True)
        if not o or o.owner!=r.owner or o.status!='paid' or not Rect(o.x,o.y,o.w,o.h).contains(Rect(r.x,r.y,r.w,r.h)): raise HTTPException(409,'Space unavailable')
        if self.s.scalar(select(func.count()).select_from(Artwork).where(Artwork.order_id==r.order_id))>=settings.ai_max_drafts_per_order: raise HTTPException(429,'Artwork limit reached')
        aid=uuid.uuid4().hex;a=Artwork(id=aid,owner=r.owner,order_id=r.order_id,title=r.title,caption=r.caption,image='');self.s.add(a)
        MediaService(self.s).persist(a,image)
        self.s.add(StudioPlacement(artwork_id=aid,order_id=r.order_id,x=r.x,y=r.y,w=r.w,h=r.h,status='draft',created=self.now()))
        j.status='complete';j.artwork_id=aid;r.finished=self.now();r.prompt='';self.s.commit()
    def expire_running(self,seconds=1800):
        lock_writes(self.s);now=self.now();rows=self.s.execute(select(GenerationRequest,GenerationJob).join(GenerationJob,GenerationJob.id==GenerationRequest.id).where(GenerationJob.status=='running',GenerationRequest.started<=now-seconds)).all()
        for r,j in rows:j.status='uncertain';r.finished=now;r.error_code='worker_interrupted';r.prompt=''
        self.s.commit();return len(rows)
    def cancel(self,id,wallet):
        lock_writes(self.s);r=self.s.get(GenerationRequest,id,populate_existing=True)
        if not r or r.owner!=wallet:raise HTTPException(404,'Generation not found')
        j=self.s.get(GenerationJob,id,populate_existing=True)
        if j.status=='cancelled':self.s.commit();return self.view(r,j)
        if j.status!='queued':raise HTTPException(409,'Only queued generations can be cancelled')
        self.s.get(User,wallet,populate_existing=True).credits+=1;r.refunded=True;r.finished=self.now();r.prompt='';j.status='cancelled';self.s.commit();return self.view(r,j)
    def refund(self,id,actor,reason):
        lock_writes(self.s);r=self.s.get(GenerationRequest,id,populate_existing=True);j=self.s.get(GenerationJob,id,populate_existing=True)
        if not r or not j:raise HTTPException(404,'Generation not found')
        if r.refunded:self.s.commit();return self.view(r,j)
        if j.status!='uncertain':raise HTTPException(409,'Only uncertain jobs can be reconciled')
        self.s.get(User,r.owner,populate_existing=True).credits+=1;r.refunded=True
        audit(self.s,actor,'generation_credit_refund',{'job_id':id,'reason':reason});self.s.commit();return self.view(r,j)
