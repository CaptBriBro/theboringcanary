from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, Field
from typing import Literal
from ..db import db
from ..security import admin, current
from ..config import settings
from ..growth.service import GrowthService, PublicCatalog
from ..growth.cards import SocialCard
from ..storage.service import MediaService

router=APIRouter(tags=['growth'])
class ReferralBody(BaseModel):
    artwork_id:str=Field(min_length=1,max_length=64)
class EventBody(BaseModel):
    event:Literal['wall_view','art_view','share_click']

@router.get('/public/catalog')
def catalog(after:str=Query('',max_length=64),limit:int=Query(100,ge=1,le=500),owner:str|None=Query(None,max_length=42),s=Depends(db)):
    return PublicCatalog(s).page(after,limit,owner)
@router.get('/public/art/{id}')
def artwork(id:str,s=Depends(db)): return PublicCatalog(s).get(id)
@router.get('/public/art/{id}/card')
def card(id:str,s=Depends(db)):
    art=PublicCatalog(s).get(id)
    return Response(SocialCard.render(MediaService(s).image(id),art),media_type='image/jpeg',headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff'})
@router.post('/growth/referral')
def referral(b:ReferralBody,w=Depends(current),s=Depends(db)):
    return GrowthService(s).claim(w,b.artwork_id)
@router.post('/growth/event',status_code=204)
def event(b:EventBody,s=Depends(db)):
    if settings.growth_analytics_enabled: GrowthService(s).record(b.event)
    return Response(status_code=204)
@router.get('/public/history')
def history(s=Depends(db)): return GrowthService(s).history()
@router.get('/public/history/{day}')
def frame(day:str,s=Depends(db)): return GrowthService(s).frame(day)
@router.get('/admin/growth')
def overview(w=Depends(admin),s=Depends(db)):
    return {'analytics_enabled':settings.growth_analytics_enabled,**GrowthService(s).overview()}
@router.post('/admin/growth/snapshot')
def snapshot(w=Depends(admin),s=Depends(db)): return GrowthService(s).snapshot()
