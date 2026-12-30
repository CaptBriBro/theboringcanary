"""Decode only bounded raster images and re-encode without source metadata."""
import base64
import io
from dataclasses import dataclass
from PIL import Image, ImageOps
from .objects import MAX_OBJECT_BYTES

@dataclass(frozen=True)
class ProcessedImage:
    full: bytes
    thumb: bytes
    width: int
    height: int

    @property
    def size(self): return len(self.full) + len(self.thumb)

class ImageProcessor:
    @staticmethod
    def encode(data: str) -> ProcessedImage:
        if not data or len(data) > ((MAX_OBJECT_BYTES+2)//3)*4:
            raise ValueError('Invalid source image size')
        raw = base64.b64decode(data, validate=True)
        if len(raw) > MAX_OBJECT_BYTES: raise ValueError('Invalid source image size')
        with Image.open(io.BytesIO(raw)) as im:
            if im.format not in ('PNG', 'JPEG', 'WEBP') or getattr(im, 'n_frames', 1) != 1:
                raise ValueError('Unsupported image')
            if min(im.size)<1 or max(im.size)>4096 or im.width*im.height>16_000_000:
                raise ValueError('Image dimensions exceed limit')
            im.load()
            img = ImageOps.exif_transpose(im).convert('RGBA')
            background = Image.new('RGBA', img.size, (255,255,255,255))
            background.alpha_composite(img)
            full = background.convert('RGB')
            full.thumbnail((1024,1024), Image.Resampling.LANCZOS)
            thumb = full.copy(); thumb.thumbnail((256,256), Image.Resampling.LANCZOS)
            def webp(image,quality):
                buf=io.BytesIO(); image.save(buf, 'WEBP',quality=quality,method=4); return buf.getvalue()
            return ProcessedImage(webp(full,85),webp(thumb,78),full.width,full.height)
