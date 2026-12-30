from pydantic_settings import BaseSettings, SettingsConfigDict
class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore')
    environment: str = 'development'
    redis_url: str = ''
    rate_limit_secret: str = ''
    max_request_bytes: int = 65536
    database_url: str = 'sqlite:///./canary.db'
    app_origin: str = 'http://localhost:5173'
    admin_wallet: str = ''
    evm_chain_id: int = 8453
    rpc_url: str = ''
    usdc_address: str = ''
    treasury_address: str = ''
    payments_enabled: bool = False
    credit_shop_enabled: bool = False
    saas_checkout_enabled: bool = False
    saas_limits_enabled: bool = False
    business_mail_experimental: bool = False
    payment_live_approved: bool = False
    payment_confirmations: int = 12
    payment_require_finalized: bool = True
    payment_reservation_seconds: int = 900
    payment_max_active_orders: int = 3
    openai_api_key: str = ''
    image_model: str = ''
    ai_daily_generations: int = 100
    ai_wallet_daily_generations: int = 20
    ai_max_drafts_per_order: int = 30
    storage_backend: str = 'local'
    storage_local_dir: str = './private-media'
    storage_s3_bucket: str = ''
    storage_s3_region: str = 'us-east-1'
    storage_s3_endpoint: str = ''
    storage_s3_prefix: str = 'canary-media-v1'
    storage_orphan_grace_seconds: int = 86400
    growth_analytics_enabled: bool = False
    offline_mail_experimental: bool = False
    offline_mail_key_ids: str = ''
    def validate_deployment(self):
        from urllib.parse import urlsplit
        import re
        if self.environment not in ('development','production'): raise RuntimeError('Invalid environment')
        if not 16384 <= self.max_request_bytes <= 1048576: raise RuntimeError('Invalid request limit')
        if self.offline_mail_experimental:
            ids=self.offline_mail_key_ids.split(',')
            if self.environment!='development' or len(ids)!=2 or len(set(ids))!=2 or any(not re.fullmatch(r'[0-9a-f]{64}',k) for k in ids):
                raise RuntimeError('Experimental offline mail requires two distinct pinned keys and development environment')
        if self.business_mail_experimental and self.environment!='development':
            raise RuntimeError('Experimental business mail requires development environment')
        if self.environment=='production':
            u=urlsplit(self.app_origin)
            if u.scheme!='https' or not u.hostname or u.username or u.password or u.path or u.query or u.fragment: raise RuntimeError('Production requires an HTTPS origin without a path')
            if not re.fullmatch(r'0x[0-9a-fA-F]{40}',self.admin_wallet) or int(self.admin_wallet,16)==0: raise RuntimeError('Configure a nonzero administrator wallet')
            if not self.redis_url or len(self.rate_limit_secret)<32: raise RuntimeError('Production requires Redis and a strong rate-limit secret')
            if not self.database_url.startswith('postgresql+psycopg://'): raise RuntimeError('Production requires PostgreSQL; SQLite remains supported in development')
        if self.payments_enabled:
            if self.evm_chain_id != 84532 and not self.payment_live_approved: raise RuntimeError('Non-staging payment network requires explicit PAYMENT_LIVE_APPROVED')
            if not self.rpc_url or not self.payment_require_finalized or self.payment_confirmations<1: raise RuntimeError('Configure finalized blockchain payment verification')
            for value in (self.usdc_address,self.treasury_address):
                if not re.fullmatch(r'0x[0-9a-fA-F]{40}',value) or int(value,16)==0: raise RuntimeError('Configure token and treasury addresses')
settings = Settings()
