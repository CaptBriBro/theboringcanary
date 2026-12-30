from fastapi import APIRouter, Request, HTTPException
from sqlalchemy import text
from starlette.concurrency import run_in_threadpool
from ..db import engine
from ..config import settings
from ..deploy import schema_current
router=APIRouter(tags=['health'])
@router.get('/health')
def health(): return {'status':'ok'}

def check_db():
    with engine.connect() as conn:
        conn.execute(text('SELECT 1'))
        return settings.environment!='production' or schema_current(conn)

@router.get('/ready')
async def ready(request:Request):
    try:
        if not await run_in_threadpool(check_db) or not await request.app.state.limiter.ping(): raise RuntimeError()
    except Exception: raise HTTPException(503,'Service not ready')
    return {'status':'ready'}
