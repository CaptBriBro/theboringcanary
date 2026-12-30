import httpx,base64
from fastapi import HTTPException
from .config import settings
class ImageService:
    def __init__(self):
        if not settings.openai_api_key or not settings.image_model: raise HTTPException(503,'Image generation not configured')
    def generate(self,prompt):
        try:
            r=httpx.post('https://api.openai.com/v1/images/generations',headers={'Authorization':'Bearer '+settings.openai_api_key},json={'model':settings.image_model,'prompt':prompt,'n':1,'size':'1024x1024','quality':'medium','output_format':'png'},timeout=180); r.raise_for_status(); result=r.json()['data'][0]['b64_json']; data=base64.b64decode(result,validate=True)
            if len(data)>8*1024*1024 or not data.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError()
            return result
        except Exception: raise HTTPException(502,'Image generation failed; credit reserved, contact support')
