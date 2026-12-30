import base64
from pydantic import Field
from ..operations.generation import GenerationQueue
from fastapi import APIRouter,Depends,HTTPException
from fastapi.responses import Response
from ..db import db
from ..security import current,admin
from ..schemas import ArtInput,Rectangle
from ..studio import StudioService
from ..models import Artwork
router=APIRouter(tags=['studio'])
class StudioInput(ArtInput,Rectangle): pass
class QueuedInput(StudioInput):
    request_key:str=Field(pattern=r"^[a-zA-Z0-9_-]{16,64}$")
@router.get('/studio/orders/{id}')
def list_art(id:str,w=Depends(current),s=Depends(db)): return StudioService(s).list(id,w)
@router.post('/studio/orders/{id}/generate',status_code=202)
def generate(id:str,b:QueuedInput,w=Depends(current),s=Depends(db)):
    return GenerationQueue(s).enqueue(id,w,StudioInput(**b.model_dump(exclude={'request_key'})),b.request_key)
@router.get('/studio/art/{id}/image')
def image(id:str,variant:str='full',w=Depends(current),s=Depends(db)):
    from ..storage.service import MediaService
    from sqlalchemy.orm import load_only
    a=s.get(Artwork,id,options=[load_only(Artwork.id,Artwork.owner)])
    if not a or a.owner!=w: raise HTTPException(404,'Not found')
    return Response(MediaService(s).image(id,variant,wallet=w),media_type='image/webp',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
@router.post('/studio/art/{id}/submit')
def submit(id:str,w=Depends(current),s=Depends(db)): StudioService(s).submit(id,w); return {'ok':True}
@router.delete('/studio/art/{id}')
def discard(id:str,w=Depends(current),s=Depends(db)): StudioService(s).discard(id,w); return {'ok':True}
