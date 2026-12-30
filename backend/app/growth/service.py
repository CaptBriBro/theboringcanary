import json
from datetime import datetime, timezone, timedelta
from fastapi import HTTPException
from sqlalchemy import select, func, delete, exists
from sqlalchemy.orm import Session
from ..models import Artwork, Order, StudioPlacement, GrowthReferral, GrowthDaily, WallSnapshot, User
from ..locking import lock_writes

EVENTS = frozenset(('wall_view','art_view','share_click'))

def utc_day():
    return datetime.now(timezone.utc).date().isoformat()

class PublicCatalog:
    def __init__(self, session: Session): self.s = session
    @staticmethod
    def query():
        return (select(Artwork.id, Artwork.title, Artwork.caption, Artwork.owner,
                       Order.x.label('ox'), Order.y.label('oy'), Order.w.label('ow'), Order.h.label('oh'),
                       StudioPlacement.x, StudioPlacement.y, StudioPlacement.w, StudioPlacement.h)
                .join(Order, Order.id == Artwork.order_id)
                .outerjoin(StudioPlacement, StudioPlacement.artwork_id == Artwork.id)
                .where(Artwork.approved.is_(True), Order.status == 'paid', (StudioPlacement.artwork_id.is_(None) | (StudioPlacement.status == 'published'))))
    @staticmethod
    def item(row):
        return {**{k:getattr(row,k) for k in ('id','title','caption','owner')},
                **{k:getattr(row,k) if getattr(row,k) is not None else getattr(row,'o'+k) for k in ('x','y','w','h')}}
    def get(self, artwork_id):
        r=self.s.execute(self.query().where(Artwork.id==artwork_id)).first()
        if not r: raise HTTPException(404,'Artwork not found')
        return self.item(r)
    def page(self, after='', limit=100, owner=None):
        q=self.query().where(Artwork.id>after)
        if owner is not None:
            import re
            if not re.fullmatch(r"0x[0-9a-fA-F]{40}",owner) or int(owner,16)==0:
                raise HTTPException(422,"Invalid wallet address")
            q=q.where(Artwork.owner==owner.lower())
        rows=self.s.execute(q.order_by(Artwork.id).limit(limit+1)).all()
        return {'items':[self.item(r) for r in rows[:limit]],'next':rows[limit-1].id if len(rows)>limit else None}

class GrowthService:
    def __init__(self, session: Session): self.s=session; self.catalog=PublicCatalog(session)
    def claim(self, wallet, art_id):
        lock_writes(self.s)
        art=self.catalog.get(art_id)
        if wallet==art['owner']: raise HTTPException(422,'Self-referral is not allowed')
        if not self.s.get(User,wallet): raise HTTPException(403,'Wallet not registered')
        old=self.s.get(GrowthReferral,wallet)
        if old:
            if old.artwork_id!=art_id: raise HTTPException(409,'Referral already attributed')
            self.s.commit(); return {'attributed':True}
        self.s.add(GrowthReferral(wallet=wallet,referrer=art['owner'],artwork_id=art_id,created=int(datetime.now(timezone.utc).timestamp())))
        self.s.commit(); return {'attributed':True}
    def record(self,event):
        if event not in EVENTS: raise HTTPException(422,'Unknown event')
        # Atomic upsert, no user identifiers, IP, cookies or event payloads.
        dialect=self.s.get_bind().dialect.name
        if dialect=='sqlite': from sqlalchemy.dialects.sqlite import insert
        elif dialect=='postgresql': from sqlalchemy.dialects.postgresql import insert
        else: raise RuntimeError('Unsupported database')
        q=insert(GrowthDaily).values(day=utc_day(),event=event,count=1)
        self.s.execute(q.on_conflict_do_update(index_elements=['day','event'],set_={'count':GrowthDaily.count+1}))
        self.s.commit()
    def overview(self):
        days=(datetime.now(timezone.utc).date()-timedelta(days=29)).isoformat()
        totals=dict(self.s.execute(select(GrowthDaily.event,func.sum(GrowthDaily.count)).where(GrowthDaily.day>=days).group_by(GrowthDaily.event)).all())
        # All-time overlap, not a causal conversion measure.
        paid=exists(select(Order.id).where(Order.owner==GrowthReferral.wallet,Order.status=='paid'))
        return {'events':{e:int(totals.get(e,0)) for e in sorted(EVENTS)},'attributed_wallets':self.s.scalar(select(func.count()).select_from(GrowthReferral)),
                'attributed_wallets_with_paid_order':self.s.scalar(select(func.count()).select_from(GrowthReferral).where(paid)),
                'snapshots':self.s.scalar(select(func.count()).select_from(WallSnapshot))}
    def snapshot(self):
        lock_writes(self.s); day=utc_day()
        old=self.s.get(WallSnapshot,day)
        if old: self.s.commit(); return {'day':day,'created':False}
        rows=self.s.execute(self.catalog.query().order_by(Artwork.id).limit(10001)).all()
        if len(rows)>10000: raise HTTPException(409,'Snapshot artwork limit exceeded')
        layout=[{k:v for k,v in self.catalog.item(r).items() if k in ('id','x','y','w','h')} for r in rows]
        sold=self.s.scalar(select(func.coalesce(func.sum(Order.w*Order.h),0)).where(Order.status=='paid'))
        self.s.add(WallSnapshot(day=day,sold_pixels=sold,artworks=len(layout),layout=json.dumps(layout,separators=(',',':'))))
        self.s.commit();return {'day':day,'created':True}
    def history(self):
        return [{'day':r.day,'sold_pixels':r.sold_pixels,'artworks':r.artworks} for r in self.s.scalars(select(WallSnapshot).order_by(WallSnapshot.day.desc()).limit(366))][::-1]
    def frame(self,day):
        row=self.s.get(WallSnapshot,day)
        if not row: raise HTTPException(404,'Snapshot not found')
        # Never re-expose a removed or unapproved artwork through historical frames.
        allowed=set(self.s.scalars(self.catalog.query().with_only_columns(Artwork.id)))
        return {'day':day,'items':[a for a in json.loads(row.layout) if a['id'] in allowed]}
    def cleanup(self):
        cutoff=(datetime.now(timezone.utc).date()-timedelta(days=90)).isoformat()
        n=self.s.execute(delete(GrowthDaily).where(GrowthDaily.day<cutoff)).rowcount
        self.s.commit();return {'daily_counters_removed':n}
