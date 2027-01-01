import hashlib
from fastapi import HTTPException, UploadFile
from .config import settings
from PIL import Image
from pypdf import PdfReader


SIGNATURES = {
    b"%PDF-": ("application/pdf", "pdf"),
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
    b"II*\x00": ("image/tiff", "tif"),
    b"MM\x00*": ("image/tiff", "tif"),
}

def check_content(f: UploadFile, content_type: str):
    f.file.seek(0)
    try:
        if content_type == "application/pdf":
            reader = PdfReader(f.file)
            
            if reader.is_encrypted and reader.decrypt("") == 0:
                raise HTTPException(422, "Password-protected PDF. Upload an unlocked copy.")
            pages = len(reader.pages)
            if pages > settings.max_pages:
                raise HTTPException(422, "Too many pages")
        else:
            with Image.open(f.file) as img:
                pages = getattr(img, "n_frames", 1)
                if pages > settings.max_pages:
                    raise HTTPException(422, "Too many pages")
                for i in range(pages):
                    img.seek(i)
                    if img.width * img.height > settings.max_pixels:
                        raise HTTPException(422, "Image dimensions too large")
        if pages == 0:
            raise HTTPException(422, "Document has no pages")
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(422, "File is corrupted or unreadable")
    finally:
        f.file.seek(0)

def inspect(f: UploadFile):
    head = f.file.read(8)
    match = next((v for k, v in SIGNATURES.items() if head.startswith(k)), None)
    if not match:
        raise HTTPException(415, "Unsupported file type")
    f.file.seek(0)
    digest, size = hashlib.sha256(), 0
    while chunk := f.file.read(1024 * 1024):
        size += len(chunk)
        if size > settings.max_file_mb * 1024 * 1024:
            raise HTTPException(413, "File too large")
        digest.update(chunk)
    check_content(f, match[0])
    return (*match, size, digest.hexdigest())