"""Authenticated reports and auditable, non-financial moderation decisions."""
import time, uuid
from fastapi import HTTPException
from sqlalchemy import select, func, update
from ..models import Artwork, ArtworkReport, StudioPlacement, User, Order, PaymentEvidence, ReconciliationNote
from ..growth.service import PublicCatalog
from ..locking import lock_writes
from ..operations.policy import audit

CATEGORIES=frozenset(('spam','fraud','harassment','sexual','violence','copyright','other'))

class ModerationService:
    def __init__(self,s,clock=time.time): self.s=s; self.clock=clock
    def report(self,art_id,wallet,category,details):
        details=details.strip()
        if category not in CATEGORIES or len(details)>1000: raise HTTPException(422,'Invalid report')
        lock_writes(self.s)
        if not self.s.get(User,wallet): raise HTTPException(403,'Wallet not registered')
        # Retry is idempotent even if the artwork was removed in the meantime.
        previous=self.s.scalar(select(ArtworkReport).where(ArtworkReport.artwork_id==art_id,ArtworkReport.reporter==wallet))
        if previous:
            if (previous.category,previous.details)!=(category,details): raise HTTPException(409,'Report already submitted')
            self.s.commit(); return {'id':previous.id,'status':previous.status}
        PublicCatalog(self.s).get(art_id)
        now=int(self.clock()); day=now-now%86400
        if self.s.scalar(select(func.count()).select_from(ArtworkReport).where(ArtworkReport.reporter==wallet,ArtworkReport.created>=day))>=10:
            raise HTTPException(429,'Daily report limit reached')
        r=ArtworkReport(id=uuid.uuid4().hex,artwork_id=art_id,reporter=wallet,category=category,details=details,created=now,status='open')
        self.s.add(r); self.s.commit(); return {'id':r.id,'status':r.status}
    def list(self,status='open',offset=0,limit=50):
        q=select(ArtworkReport).where(ArtworkReport.status==status).order_by(ArtworkReport.created.desc(),ArtworkReport.id).offset(offset).limit(limit)
        return [{k:getattr(r,k) for k in ('id','artwork_id','reporter','category','details','created','status','resolved','resolution')} for r in self.s.scalars(q)]
    def _hide(self,art_id):
        a=self.s.get(Artwork,art_id,populate_existing=True)
        if not a or not a.approved: raise HTTPException(409,'Artwork is not published')
        a.approved=False
        p=self.s.get(StudioPlacement,art_id,populate_existing=True)
        if p: p.status='removed'
        else:
            o=self.s.get(Order,a.order_id)
            if not o: raise HTTPException(409,'Missing order')
            self.s.add(StudioPlacement(artwork_id=art_id,order_id=o.id,x=o.x,y=o.y,w=o.w,h=o.h,status='removed',created=int(self.clock())))
    def hide(self,art_id,actor,reason):
        reason=self.reason(reason); lock_writes(self.s); self._hide(art_id)
        self.s.execute(update(ArtworkReport).where(ArtworkReport.artwork_id==art_id,ArtworkReport.status=='open').values(status='removed',resolved=int(self.clock()),resolution=reason))
        audit(self.s,actor,'artwork_remove',{'artwork_id':art_id,'reason':reason}); self.s.commit()
        return {'status':'removed'}
    @staticmethod
    def reason(reason):
        reason=reason.strip()
        if not 3<=len(reason)<=1000: raise HTTPException(422,'Resolution reason required')
        return reason
    def resolve(self,id,actor,decision,reason):
        reason=self.reason(reason)
        if decision not in ('dismiss','remove'): raise HTTPException(422,'Invalid decision')
        lock_writes(self.s); r=self.s.get(ArtworkReport,id,populate_existing=True)
        if not r: raise HTTPException(404,'Report not found')
        if r.status!='open': raise HTTPException(409,'Report already resolved')
        if decision=='remove':
            # Close all related open reports atomically; do not free purchased cells.
            return self.hide(r.artwork_id,actor,reason)
        r.status='dismissed'; r.resolved=int(self.clock()); r.resolution=reason
        audit(self.s,actor,'report_dismiss',{'report_id':id,'reason':reason}); self.s.commit(); return {'status':r.status}

class ReconciliationJournal:
    """Append-only operational notes; never marks a payment refunded or allocated."""
    def __init__(self,s): self.s=s
    def add(self,id,actor,note):
        note=ModerationService.reason(note); lock_writes(self.s)
        o=self.s.get(Order,id,populate_existing=True)
        if not o or o.status!='payment_review' or not self.s.get(PaymentEvidence,id): raise HTTPException(404,'Payment review not found')
        n=ReconciliationNote(id=uuid.uuid4().hex,order_id=id,actor=actor,note=note,created=int(time.time())); self.s.add(n)
        audit(self.s,actor,'payment_review_note',{'order_id':id,'note_id':n.id}); self.s.commit(); return {'id':n.id}
    def list(self,id,offset=0):
        o=self.s.get(Order,id)
        if not o or o.status!='payment_review': raise HTTPException(404,'Payment review not found')
        return [{k:getattr(n,k) for k in ('id','actor','note','created')} for n in self.s.scalars(select(ReconciliationNote).where(ReconciliationNote.order_id==id).order_by(ReconciliationNote.created.desc(),ReconciliationNote.id).offset(offset).limit(50))]
