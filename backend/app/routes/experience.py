from fastapi import APIRouter, Depends
from ..db import db
from ..security import current
from ..experience.service import ActivityService

router = APIRouter(tags=['experience'])

@router.get('/me/activity')
def activity(wallet=Depends(current), s=Depends(db)):
    return ActivityService(s).summary(wallet)
