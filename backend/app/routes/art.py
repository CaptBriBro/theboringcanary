from fastapi import APIRouter,Depends
from fastapi.responses import Response
from ..db import db
from ..growth.service import PublicCatalog
from ..storage.service import MediaService
router=APIRouter(tags=['art'])
@router.get('/art/{id}')
def art(id:str,s=Depends(db)):
    return PublicCatalog(s).get(id)
@router.get('/art/{id}/image')
def art_image(id:str,variant:str='full',s=Depends(db)):
    PublicCatalog(s).get(id)
    return Response(MediaService(s).image(id,variant),media_type='image/webp',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
