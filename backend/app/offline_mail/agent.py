"""Run independently of the platform, once per separate trust domain.
Experimental staging only. Put behind HTTPS and a request/rate limiting proxy.
"""
import os
import time
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, ConfigDict, Field
from .protocol import ReleaseAuthority

class ReleaseInput(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    id:str=Field(max_length=32)
    sender:str=Field(max_length=42)
    recipient:str=Field(max_length=42)
    kid:str=Field(max_length=64)
    box:str=Field(max_length=512)
    reply_key:str=Field(max_length=868)
    expires:int
    signature:str=Field(max_length=132)


def verify(wallet,message,signature):
    from eth_account import Account
    from eth_account.messages import encode_defunct
    try:
        return Account.recover_message(encode_defunct(text=message),signature=signature).lower()==wallet
    except Exception:
        return False


def create_app():
    origin=os.environ['OFFLINE_ALLOWED_ORIGIN']
    if not origin.startswith(('https://','http://localhost:','http://127.0.0.1:')):
        raise RuntimeError('Set an explicit staging web origin')
    key=serialization.load_pem_private_key(Path(os.environ['OFFLINE_KEY_FILE']).read_bytes(),password=None)
    authority=ReleaseAuthority(key,verify,time.time)
    app=FastAPI(title='Canary experimental release authority',docs_url=None,redoc_url=None,openapi_url=None)
    app.add_middleware(CORSMiddleware,allow_origins=[origin],allow_methods=['POST'],allow_headers=['Content-Type'])
    @app.get('/health')
    def health(): return {'kid':authority.kid,'status':'ok'}
    @app.post('/release')
    def release(body:ReleaseInput):
        try: return {'box':authority.release(**body.model_dump())}
        except (ValueError,TypeError): raise HTTPException(403,'Share release refused')
    return app
