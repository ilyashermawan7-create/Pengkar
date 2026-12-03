"""Decode untrusted signature images into bounded, metadata-free PNG evidence."""
import base64,hashlib,io,warnings,threading
from PIL import Image,ImageOps,UnidentifiedImageError
MAX_BYTES=2*1024*1024
_DECODE_SLOTS=threading.BoundedSemaphore(2)

def normalize_signature(value):
    with _DECODE_SLOTS:return _normalize_signature(value)

def _normalize_signature(value):
    try:
        if not isinstance(value,str) or ',' not in value:raise ValueError('Pilih atau gambar tanda tangan terlebih dahulu')
        prefix,encoded=value.split(',',1)
        if prefix not in ('data:image/png;base64','data:image/jpeg;base64','data:image/webp;base64'):raise ValueError('Gunakan gambar PNG, JPG, atau WebP')
        raw=base64.b64decode(encoded,validate=True)
        if not raw or len(raw)>MAX_BYTES:raise ValueError('Foto tanda tangan maksimal 2 MB')
        with warnings.catch_warnings():
            warnings.simplefilter('error',Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(raw)) as source:
                if source.format not in ('PNG','JPEG','WEBP') or source.width>4096 or source.height>4096 or source.width*source.height>8000000:raise ValueError('Resolusi gambar terlalu besar (maksimal 4096 piksel dan 8 megapiksel)')
                source.load();image=ImageOps.exif_transpose(source).convert('RGBA')
        background=Image.new('RGBA',image.size,'white');background.alpha_composite(image);image=background.convert('RGB')
        ink=ImageOps.grayscale(image).point(lambda v:255 if v<220 else 0)
        box=ink.getbbox()
        if not box or box[2]-box[0]<12 or box[3]-box[1]<5 or ink.histogram()[255]<40:raise ValueError('Tanda tangan masih kosong atau terlalu kecil')
        image=image.crop(box);image.thumbnail((1000,400));image=ImageOps.expand(image,border=12,fill='white')
        out=io.BytesIO();image.save(out,format='PNG');data=out.getvalue()
        while len(data)>256*1024:
            image=image.resize((max(1,int(image.width*.75)),max(1,int(image.height*.75))))
            out=io.BytesIO();image.save(out,format='PNG');data=out.getvalue()
        return data,hashlib.sha256(data).hexdigest()
    except ValueError:raise
    except (UnidentifiedImageError,OSError,SyntaxError,Image.DecompressionBombError,Image.DecompressionBombWarning) as error:
        raise ValueError('Gambar tanda tangan tidak dapat dibaca. Gunakan PNG, JPG, atau WebP yang valid.') from error
