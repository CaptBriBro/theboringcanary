import time,uuid
from fastapi import HTTPException
from sqlalchemy import select,func
from .models import Artwork,Order,User,StudioPlacement,GenerationJob
from .services import Service
from .studio_geometry import Rect
from .config import settings
from .ai import ImageService
from .storage.service import MediaService
from .storage.processing import ImageProcessor
from sqlalchemy.orm import load_only

class StudioService(Service):
    def order(self,id,wallet):
        o=self.s.get(Order,id)
        if not o or o.owner!=wallet or o.status!='paid': raise HTTPException(404,'Paid space not found')
        return o
    @staticmethod
    def rect(o): return Rect(o.x,o.y,o.w,o.h)
    def list(self,id,wallet):
        self.order(id,wallet)
        rows=self.s.execute(select(Artwork,StudioPlacement).options(load_only(Artwork.id,Artwork.title,Artwork.caption,Artwork.approved)).outerjoin(StudioPlacement,StudioPlacement.artwork_id==Artwork.id).where(Artwork.order_id==id)).all()
        return {'credits':self.s.get(User,wallet).credits,'storage':MediaService(self.s).usage(wallet),'storage_limit':MediaService(self.s).limits(wallet)['wallet_bytes'],'artworks':[{'id':a.id,'title':a.title,'caption':a.caption,'status':p.status if p else ('published' if a.approved else 'review'),'rectangle':{k:getattr(p,k) for k in ('x','y','w','h')} if p else None} for a,p in rows]}
    def generate(self,id,wallet,b):
        service=ImageService(); media=MediaService(self.s)
        self.lock(); o=self.order(id,wallet); u=self.s.get(User,wallet)
        r=Rect(b.x,b.y,b.w,b.h)
        if not self.rect(o).contains(r): raise HTTPException(422,'Rectangle outside purchased space')
        now=int(time.time()); day=now-now%86400
        query=select(func.count()).select_from(GenerationJob).where(GenerationJob.created>=day)
        if self.s.scalar(query)>=settings.ai_daily_generations or self.s.scalar(query.where(GenerationJob.owner==wallet))>=settings.ai_wallet_daily_generations: raise HTTPException(429,'Daily generation cap reached')
        if self.s.scalar(select(func.count()).select_from(Artwork).where(Artwork.order_id==id))>=settings.ai_max_drafts_per_order: raise HTTPException(429,'Artwork limit reached; delete unused drafts')
        if u.credits<1: raise HTTPException(429,'No AI credits')
        media.check_capacity(wallet,1)
        u.credits-=1; job=GenerationJob(id=uuid.uuid4().hex,owner=wallet,created=now,status='running'); self.s.add(job); self.s.commit()
        try: image=ImageProcessor.encode(service.generate(b.prompt))
        except Exception:
            self.lock(); job.status='failed'; self.s.commit(); raise
        self.lock(); aid=uuid.uuid4().hex
        if self.s.scalar(select(func.count()).select_from(Artwork).where(Artwork.order_id==id))>=settings.ai_max_drafts_per_order:
            job.status='failed'; self.s.commit(); raise HTTPException(429,'Artwork limit reached while generating')
        try:
            a=Artwork(id=aid,order_id=id,owner=wallet,title=b.title,caption=b.caption,image='')
            self.s.add(a); media.persist(a,image)
            self.s.add(StudioPlacement(artwork_id=aid,order_id=id,x=r.x,y=r.y,w=r.w,h=r.h,status='draft',created=now)); job.status='complete'; job.artwork_id=aid; self.s.commit()
        except Exception:
            self.s.rollback(); self.lock(); job=self.s.get(GenerationJob,job.id)
            if job.status=='running': job.status='failed'
            self.s.commit(); raise
        return {'id':aid,'status':'draft'}
    def owned(self,id,wallet):
        a=self.s.get(Artwork,id); p=self.s.get(StudioPlacement,id)
        if not a or a.owner!=wallet or not p: raise HTTPException(404,'Draft not found')
        return a,p
    def submit(self,id,wallet):
        self.lock(); a,p=self.owned(id,wallet)
        if p.status!='draft': raise HTTPException(409,'Draft required')
        p.status='review'; self.s.commit()
    def discard(self,id,wallet):
        self.lock(); a,p=self.owned(id,wallet)
        if p.status not in ('draft','rejected'): raise HTTPException(409,'Only drafts or rejected works can be deleted')
        MediaService(self.s).forget(id); self.s.delete(p); self.s.delete(a); self.s.commit()
    def approve(self,id):
        self.lock(); a=self.s.get(Artwork,id); p=self.s.get(StudioPlacement,id)
        if not a or not p or p.status!='review': raise HTTPException(409,'Review required')
        o=self.order(a.order_id,a.owner); r=self.rect(p)
        if not self.rect(o).contains(r): raise HTTPException(422,'Invalid placement')
        for old in self.s.scalars(select(Artwork).options(load_only(Artwork.id)).where(Artwork.order_id==o.id,Artwork.approved==True)):
            op=self.s.get(StudioPlacement,old.id); other=self.rect(op or o)
            if r.overlaps(other): raise HTTPException(409,'Overlaps a published artwork')
        media=MediaService(self.s)
        media.image(id,'full',wallet=a.owner); media.image(id,'thumb',wallet=a.owner)
        a.approved=True; p.status='published'; self.s.commit()
    def reject(self,id):
        self.lock(); a=self.s.get(Artwork,id); p=self.s.get(StudioPlacement,id)
        if not a or not p or p.status!='review': raise HTTPException(409,'Review required')
        p.status='rejected'; self.s.commit()
