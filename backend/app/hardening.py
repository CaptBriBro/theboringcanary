"""Bounded JSON request bodies and per-client rate limits, with no payload logging."""
import hashlib, hmac, time, threading
from dataclasses import dataclass
from starlette.responses import JSONResponse

@dataclass(frozen=True)
class Rule:
    name: str
    limit: int
    seconds: int = 60

def rule_for(method, path):
    if path.startswith('/auth/'): return Rule('auth', 20)
    if method=='POST' and path.endswith('/report'): return Rule('reports', 10)
    if path=='/growth/event': return Rule('analytics', 60)
    if method=='POST' and path.endswith('/generate'): return Rule('ai', 10)
    if method=='POST' and path=='/wall/reserve': return Rule('reserve', 12)
    if method not in ('GET','HEAD','OPTIONS'): return Rule('write', 90)
    return Rule('read', 600)

class RedisLimiter:
    SCRIPT = """local n=redis.call('INCR', KEYS[1]); if n==1 then redis.call('EXPIRE', KEYS[1], ARGV[1]) end; return n"""
    def __init__(self,url):
        from redis.asyncio import Redis
        self.client=Redis.from_url(url,socket_connect_timeout=1,socket_timeout=1)
    async def allow(self,key,rule):
        bucket=int(time.time())//rule.seconds
        n=await self.client.eval(self.SCRIPT,1,f'canary:rl:{rule.name}:{key}:{bucket}',rule.seconds+1)
        return n<=rule.limit
    async def ping(self): return await self.client.ping()
    async def close(self): await self.client.aclose()

class MemoryLimiter:
    """Bounded development fallback, not shared across worker processes."""
    def __init__(self): self.entries={}; self.lock=threading.Lock()
    async def allow(self,key,rule):
        now=int(time.time()); bucket=now//rule.seconds
        with self.lock:
            if len(self.entries)>=10000:
                self.entries={k:v for k,v in self.entries.items() if v[1]>now}
                if len(self.entries)>=10000 and (rule.name,key,bucket) not in self.entries: return False
            k=(rule.name,key,bucket); n=self.entries.get(k,(0,0))[0]+1
            self.entries[k]=(n,(bucket+1)*rule.seconds)
            return n<=rule.limit
    async def ping(self): return True
    async def close(self): pass

class RequestGuard:
    def __init__(self,app,limiter,secret,max_bytes=65536):
        self.app=app; self.limiter=limiter; self.secret=secret.encode(); self.max_bytes=max_bytes
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        async def reject(status,message,headers=None):
            await JSONResponse({'detail':message},status_code=status,headers=headers)(scope,receive,send)
        path=scope['path']; method=scope['method']
        if path not in ('/health','/ready') and method!='OPTIONS':
            # ASGI server may trust forwarded addresses only from the isolated proxy.
            host=(scope.get('client') or ('unknown',0))[0]
            key=hmac.new(self.secret,host.encode(),hashlib.sha256).hexdigest()
            rule=rule_for(method,path)
            try: allowed=await self.limiter.allow(key,rule)
            except Exception: return await reject(503,'Rate limiting temporarily unavailable')
            if not allowed: return await reject(429,'Too many requests',{'Retry-After':str(rule.seconds)})
        if method not in ('GET','HEAD','OPTIONS'):
            lengths=[v for k,v in scope.get('headers',[]) if k==b'content-length']
            if lengths:
                try:
                    if len(lengths)!=1 or int(lengths[0])<0: raise ValueError()
                    if int(lengths[0])>self.max_bytes: return await reject(413,'Request too large')
                except ValueError: return await reject(400,'Invalid content length')
            chunks=[]; total=0
            while True:
                msg=await receive()
                if msg['type']=='http.disconnect': return
                part=msg.get('body',b''); total+=len(part)
                if total>self.max_bytes: return await reject(413,'Request too large')
                chunks.append(part)
                if not msg.get('more_body',False): break
            data=b''.join(chunks); original_receive=receive; delivered=False
            async def receive():
                nonlocal delivered
                if not delivered:
                    delivered=True; return {'type':'http.request','body':data,'more_body':False}
                return await original_receive()
        await self.app(scope,receive,send)

class SecurityHeaders:
    def __init__(self,app): self.app=app
    async def __call__(self,scope,receive,send):
        if scope['type']!='http': return await self.app(scope,receive,send)
        async def wrapped(message):
            if message['type']=='http.response.start':
                headers=list(message.get('headers',[])); existing={k.lower() for k,v in headers}
                defaults={b'x-content-type-options':b'nosniff',b'x-frame-options':b'DENY',b'referrer-policy':b'no-referrer',b'permissions-policy':b'camera=(), microphone=(), geolocation=()',b'cache-control':b'no-store'}
                headers.extend((k,v) for k,v in defaults.items() if k not in existing)
                message={**message,'headers':headers}
            await send(message)
        await self.app(scope,receive,wrapped)
