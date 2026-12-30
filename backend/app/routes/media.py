from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from ..db import db
from ..models import ImageStoragePolicy, ImageStorageOverride, User
from ..security import current, admin, address
from ..storage.service import MediaService
from ..config import settings

router=APIRouter(tags=['media'])
class StorageLimits(BaseModel):
    wallet_bytes: int = Field(ge=1,le=1024**4)
    total_bytes: int = Field(ge=1,le=1024**4)
class StorageOverride(BaseModel):
    limit_bytes: int | None = Field(default=None,ge=1,le=1024**4)

@router.get('/me/art-storage')
def usage(w=Depends(current),s=Depends(db)):
    service=MediaService(s)
    return {**service.usage(w),'limit_bytes':service.limits(w)['wallet_bytes']}

@router.get('/admin/storage')
def overview(w=Depends(admin),s=Depends(db)):
    service=MediaService(s)
    return {'backend':settings.storage_backend,**service.usage(),**service.limits()}

@router.patch('/admin/storage')
def configure(b:StorageLimits,w=Depends(admin),s=Depends(db)):
    service=MediaService(s); service.lock()
    p=s.get(ImageStoragePolicy,1)
    if not p: p=ImageStoragePolicy(id=1); s.add(p)
    p.wallet_bytes=b.wallet_bytes; p.total_bytes=b.total_bytes; s.commit()
    return service.limits()

@router.get('/admin/storage/users')
def users(offset:int=Query(0,ge=0),limit:int=Query(50,ge=1,le=100),w=Depends(admin),s=Depends(db)):
    service=MediaService(s)
    return [{'wallet':wallet,**service.usage(wallet),'limit_bytes':service.limits(wallet)['wallet_bytes'],'override':s.get(ImageStorageOverride,wallet).limit_bytes if s.get(ImageStorageOverride,wallet) else None} for wallet in s.scalars(select(User.wallet).order_by(User.wallet).offset(offset).limit(limit))]

@router.patch('/admin/storage/users/{wallet}')
def override(wallet:str,b:StorageOverride,w=Depends(admin),s=Depends(db)):
    wallet=address(wallet); service=MediaService(s); service.lock()
    if not s.get(User,wallet): raise HTTPException(404,'Unknown wallet')
    p=s.get(ImageStorageOverride,wallet)
    if b.limit_bytes is None:
        if p: s.delete(p)
    elif p: p.limit_bytes=b.limit_bytes
    else: s.add(ImageStorageOverride(wallet=wallet,limit_bytes=b.limit_bytes))
    s.commit(); return {'ok':True}

@router.get('/admin/review/{id}/image')
def review_image(id:str,w=Depends(admin),s=Depends(db)):
    return Response(MediaService(s).image(id,moderator=True),media_type='image/webp',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})

@router.post('/admin/storage/migrate')
def migrate(limit:int=Query(20,ge=1,le=100),w=Depends(admin),s=Depends(db)):
    return MediaService(s).migrate(limit)

@router.post('/admin/storage/cleanup')
def cleanup(w=Depends(admin),s=Depends(db)):
    return MediaService(s).cleanup()

@router.post('/admin/storage/audit')
def audit(w=Depends(admin),s=Depends(db)):
    return MediaService(s).audit()
