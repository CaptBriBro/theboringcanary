"""Private object stores. The API, not the bucket, authorizes image reads."""
import os
import re
import tempfile
from abc import ABC, abstractmethod
from dataclasses import dataclass
from pathlib import Path
from functools import lru_cache

MAX_OBJECT_BYTES = 8 * 1024 * 1024
KEY = re.compile(r'[a-f0-9]{32}/(?:full|thumb)\.webp\Z')


def checked(key: str) -> str:
    if not KEY.fullmatch(key):
        raise ValueError('Invalid media object key')
    return key


@dataclass(frozen=True)
class ObjectInfo:
    key: str
    size: int
    modified: float


class ObjectStore(ABC):
    @abstractmethod
    def put(self, key: str, data: bytes): ...
    @abstractmethod
    def get(self, key: str) -> bytes: ...
    @abstractmethod
    def delete(self, key: str): ...
    @abstractmethod
    def objects(self): ...


class LocalStore(ObjectStore):
    def __init__(self, root):
        self.root = Path(root).resolve()
        self.root.mkdir(mode=0o700, parents=True, exist_ok=True)

    def path(self, key):
        p = self.root / checked(key)
        if not p.resolve().is_relative_to(self.root):
            raise ValueError('Invalid storage path')
        return p

    def put(self, key, data):
        if not 0 < len(data) <= MAX_OBJECT_BYTES:
            raise ValueError('Invalid object size')
        p = self.path(key)
        p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=p.parent, prefix='.tmp-')
        try:
            with os.fdopen(fd, 'wb') as f:
                f.write(data); f.flush(); os.fsync(f.fileno())
            os.replace(tmp, p)
        finally:
            Path(tmp).unlink(missing_ok=True)

    def get(self, key):
        with self.path(key).open('rb') as f:
            data = f.read(MAX_OBJECT_BYTES + 1)
        if not 0 < len(data) <= MAX_OBJECT_BYTES:
            raise ValueError('Invalid object size')
        return data

    def delete(self, key):
        p = self.path(key)
        p.unlink(missing_ok=True)
        try: p.parent.rmdir()
        except OSError: pass

    def objects(self):
        for p in self.root.glob('*/*.webp'):
            key = p.relative_to(self.root).as_posix()
            if KEY.fullmatch(key) and p.is_file():
                st = self.path(key).stat()
                yield ObjectInfo(key, st.st_size, st.st_mtime)


class S3Store(ObjectStore):
    def __init__(self, bucket, prefix, region, endpoint=None, client=None):
        if not bucket or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,80}', prefix):
            raise ValueError('A dedicated bucket/prefix is required')
        self.bucket, self.prefix = bucket, prefix + '/'
        if client is None:
            import boto3
            from botocore.config import Config
            client = boto3.client('s3', region_name=region, endpoint_url=endpoint or None,
                                  config=Config(connect_timeout=5, read_timeout=20, retries={'max_attempts': 2}, s3={'addressing_style': 'path' if endpoint else 'auto'}))
        self.client = client

    def put(self, key, data):
        if not 0 < len(data) <= MAX_OBJECT_BYTES:
            raise ValueError('Invalid object size')
        self.client.put_object(Bucket=self.bucket, Key=self.prefix+checked(key), Body=data, ContentType='image/webp', CacheControl='no-store')

    def get(self, key):
        r = self.client.get_object(Bucket=self.bucket, Key=self.prefix+checked(key))
        try:
            if not 0 < r['ContentLength'] <= MAX_OBJECT_BYTES: raise ValueError('Invalid object size')
            data = r['Body'].read(MAX_OBJECT_BYTES+1)
            if len(data) != r['ContentLength']: raise ValueError('Incomplete object')
            return data
        finally: r['Body'].close()

    def delete(self, key):
        self.client.delete_object(Bucket=self.bucket, Key=self.prefix+checked(key))

    def objects(self):
        for page in self.client.get_paginator('list_objects_v2').paginate(Bucket=self.bucket, Prefix=self.prefix):
            for item in page.get('Contents', []):
                key = item['Key'][len(self.prefix):]
                if KEY.fullmatch(key):
                    yield ObjectInfo(key, item['Size'], item['LastModified'].timestamp())


@lru_cache(maxsize=1)
def configured_store():
    from ..config import settings
    if settings.storage_backend == 'local': return LocalStore(settings.storage_local_dir)
    if settings.storage_backend == 's3': return S3Store(settings.storage_s3_bucket, settings.storage_s3_prefix, settings.storage_s3_region, settings.storage_s3_endpoint)
    raise ValueError('Unknown storage backend')
