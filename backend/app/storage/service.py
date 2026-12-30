"""SQL manifest, quotas, authorization, legacy migration and delayed garbage collection."""
import logging
import time
import uuid
from sqlalchemy import select, func
from sqlalchemy.orm import load_only
from fastapi import HTTPException
from ..models import Artwork, ArtworkAsset, ImageStoragePolicy, ImageStorageOverride, StudioPlacement
from ..services import Service
from .objects import configured_store
from .processing import ImageProcessor
from ..config import settings

log = logging.getLogger(__name__)

class MediaService(Service):
    def __init__(self, s, store=None):
        super().__init__(s)
        self.store = store if store is not None else configured_store()

    def policy(self):
        return self.s.get(ImageStoragePolicy,1) or ImageStoragePolicy(id=1,wallet_bytes=100*1024**2,total_bytes=10*1024**3)

    def usage(self,wallet=None):
        q = select(func.coalesce(func.sum(ArtworkAsset.full_bytes + ArtworkAsset.thumb_bytes),0))
        old = select(func.coalesce(func.sum(func.length(Artwork.image)),0)).where(Artwork.image!='')
        if wallet is not None:
            q=q.where(ArtworkAsset.owner==wallet); old=old.where(Artwork.owner==wallet)
        # Legacy base64 length is charged conservatively until migration.
        external=int(self.s.scalar(q)); legacy=int(self.s.scalar(old))
        return {'external_bytes':external,'legacy_bytes':legacy,'used_bytes':external+legacy}

    def limits(self,wallet=None):
        p=self.policy(); override=self.s.get(ImageStorageOverride,wallet) if wallet else None
        return {'wallet_bytes':override.limit_bytes if override else p.wallet_bytes,'total_bytes':p.total_bytes}

    def check_capacity(self,wallet,additional):
        limits=self.limits(wallet)
        if self.usage(wallet)['used_bytes']+additional>limits['wallet_bytes'] or self.usage()['used_bytes']+additional>limits['total_bytes']:
            raise HTTPException(413,'Artwork storage quota exceeded; discard unused drafts')

    def persist(self,a,processed,*,migration=False):
        """Caller holds global SQL write lock until commit. Never expose uncommitted objects."""
        if self.s.get(ArtworkAsset,a.id): raise HTTPException(409,'Artwork asset already exists')
        if not migration: self.check_capacity(a.owner,processed.size)
        object_id=uuid.uuid4().hex
        try:
            self.store.put(object_id+'/full.webp',processed.full)
            self.store.put(object_id+'/thumb.webp',processed.thumb)
        except Exception as exc:
            log.warning('Media write failed for %s: %s',a.id,type(exc).__name__)
            raise HTTPException(503,'Artwork storage unavailable') from exc
        self.s.add(ArtworkAsset(artwork_id=a.id,owner=a.owner,object_id=object_id,full_bytes=len(processed.full),thumb_bytes=len(processed.thumb),width=processed.width,height=processed.height,created=int(time.time())))
        a.image=''

    def image(self,id,variant='full',*,wallet=None,moderator=False):
        if variant not in ('full','thumb'): raise HTTPException(404,'Unknown image variant')
        a=self.s.get(Artwork,id,options=[load_only(Artwork.id,Artwork.owner,Artwork.approved)])
        if not a or (not a.approved and a.owner!=wallet and not moderator): raise HTTPException(404,'Artwork not found')
        if moderator:
            p=self.s.get(StudioPlacement,id)
            if not p or p.status!='review': raise HTTPException(404,'Artwork not in review')
        asset=self.s.get(ArtworkAsset,id)
        if asset:
            try:
                data=self.store.get(asset.object_id+'/'+variant+'.webp')
                expected=asset.full_bytes if variant=='full' else asset.thumb_bytes
                if len(data)!=expected: raise ValueError('Object size mismatch')
                return data
            except Exception as exc:
                log.warning('Media read failed for %s: %s',id,type(exc).__name__)
                raise HTTPException(503,'Artwork storage unavailable') from exc
        # Read compatibility before explicit migration. No original metadata is served.
        try:
            result=ImageProcessor.encode(a.image)
            return result.full if variant=='full' else result.thumb
        except Exception as exc: raise HTTPException(503,'Legacy artwork unavailable') from exc

    def forget(self,id):
        asset=self.s.get(ArtworkAsset,id)
        if asset: self.s.delete(asset)
        # Object deletion deferred until after SQL commit and grace period.

    def migrate(self,limit=20):
        """One artwork per transaction; no bulk destructive schema change."""
        ids=list(self.s.scalars(select(Artwork.id).where(Artwork.image!='').order_by(Artwork.id).limit(limit)))
        self.s.rollback()
        done=[]; errors=[]
        for id in ids:
            try:
                self.lock(); a=self.s.get(Artwork,id)
                if not a or not a.image: self.s.rollback(); continue
                self.persist(a,ImageProcessor.encode(a.image),migration=True)
                self.s.commit(); done.append(id)
            except Exception:
                self.s.rollback(); errors.append(id)
        return {'migrated':len(done),'failed_ids':errors,'remaining':self.s.scalar(select(func.count()).select_from(Artwork).where(Artwork.image!=''))}

    def audit(self):
        """Explicit scan, not performed during normal page loads. Counts only our managed keys."""
        self.lock()
        try:
            assets=list(self.s.scalars(select(ArtworkAsset)))
            expected={a.object_id+'/'+variant+'.webp':size for a in assets for variant,size in [('full',a.full_bytes),('thumb',a.thumb_bytes)]}
            seen=set(); physical=orphan_bytes=orphan_objects=mismatched=0
            for obj in self.store.objects():
                physical+=obj.size
                if obj.key not in expected: orphan_bytes+=obj.size; orphan_objects+=1
                else:
                    seen.add(obj.key)
                    if obj.size!=expected[obj.key]: mismatched+=1
            self.s.commit()
            return {'managed_physical_bytes':physical,'orphan_bytes':orphan_bytes,'orphan_objects':orphan_objects,'missing_objects':len(expected.keys()-seen),'size_mismatches':mismatched}
        except Exception as exc:
            self.s.rollback(); raise HTTPException(503,'Storage audit unavailable') from exc

    def cleanup(self,now=None,limit=100):
        """Dedicated prefix only; lock shared with writers, refuse fresh orphans."""
        now=time.time() if now is None else now
        self.lock()
        try:
            live=set(self.s.scalars(select(ArtworkAsset.object_id)))
            removed=0; freed=0; failures=0
            cutoff=now-max(3600,settings.storage_orphan_grace_seconds)
            for obj in self.store.objects():
                if removed+failures>=limit: break
                if obj.key.split('/')[0] in live or obj.modified>cutoff: continue
                try: self.store.delete(obj.key); removed+=1; freed+=obj.size
                except Exception: failures+=1
            self.s.commit(); return {'deleted_objects':removed,'freed_bytes':freed,'failures':failures}
        except Exception as exc:
            self.s.rollback(); raise HTTPException(503,'Storage cleanup unavailable') from exc
