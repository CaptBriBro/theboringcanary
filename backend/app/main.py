import time,uuid,base64,re
from contextlib import asynccontextmanager
from fastapi import FastAPI,Depends,HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel,Field
from sqlalchemy import select,delete,func
from sqlalchemy.exc import IntegrityError
from .db import Base,engine,Session,db
from .models import *
from .security import AuthService,current,admin,address,verify
from .services import MailService,WallService
from .payments import PaymentVerifier
from .config import settings
from .hardening import RedisLimiter, MemoryLimiter, RequestGuard, SecurityHeaders
from .deploy import schema_current, seed
import secrets, logging
audit_logger=logging.getLogger("uvicorn.error")
settings.validate_deployment()
limiter=RedisLimiter(settings.redis_url) if settings.redis_url else MemoryLimiter()
@asynccontextmanager
async def lifespan(app):
    if settings.environment=='production':
        with engine.connect() as conn:
            if not schema_current(conn): raise RuntimeError('Run database migrations before startup')
        # Seed is performed by the one-shot migration container, not by each worker.
        with Session() as s:
            if any(not s.get(model,1) for model in (Policy,ImageStoragePolicy,PendingMailPolicy,OperationsPolicy)):
                raise RuntimeError('Run database bootstrap before startup')
        await limiter.ping()
    else:
        Base.metadata.create_all(engine); seed()
    app.state.limiter=limiter
    try: yield
    finally: await limiter.close()
app=FastAPI(title='theboringcanary',lifespan=lifespan,docs_url=None if settings.environment=='production' else '/docs',redoc_url=None if settings.environment=='production' else '/redoc',openapi_url=None if settings.environment=='production' else '/openapi.json')
@app.middleware('http')
async def private_cache_policy(request, call_next):
    response = await call_next(request)
    if request.headers.get('authorization') or request.url.path.startswith(('/auth/','/admin/','/messages','/keys','/mail/','/contacts','/me','/studio','/growth/','/wall/payment-watches','/public/integrations/','/saas/')):
        response.headers['Cache-Control'] = 'no-store'
    if getattr(request.state,'admin_authorized',False) and request.method in ('POST','PATCH','DELETE','PUT'):
        route=getattr(request.scope.get('route'),'path','unknown')
        audit_logger.info('admin mutation method=%s route=%s status=%s',request.method,route,response.status_code)
    return response

from .routes import auth,mail,wall,admin,art,health,studio,media,growth,operations,finance,moderation,commerce,experience,connect,business,saas,secure_business
for module in (auth,mail,wall,admin,art,health,studio,media,growth,operations,finance,moderation,commerce,experience,connect,business,saas,secure_business): app.include_router(module.router)

# Outermost security headers also cover CORS and guard rejections.
app.add_middleware(RequestGuard,limiter=limiter,secret=settings.rate_limit_secret or secrets.token_hex(32),max_bytes=settings.max_request_bytes)
app.add_middleware(CORSMiddleware,allow_origins=[settings.app_origin],allow_methods=['GET','POST','PATCH','DELETE'],allow_headers=['Authorization','Content-Type'])
app.add_middleware(SecurityHeaders)
