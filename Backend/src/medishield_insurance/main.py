
import secrets, uuid
from contextlib import asynccontextmanager
from fastapi import Depends, FastAPI, File, Header, HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from .config import settings
from .db import Base, Case, Document, Session, engine
from .storage import ensure_bucket, put
from .validation import inspect
from .worker import process_case

@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine) 
    ensure_bucket()
    yield

app = FastAPI(lifespan=lifespan)

def auth(x_api_key: str = Header()):
    if not secrets.compare_digest(x_api_key, settings.api_key):
        raise HTTPException(401, "Invalid API key")

def find_by_key(key):
    with Session() as db:
        return db.scalar(select(Case).where(Case.idempotency_key == key))

@app.post("/v1/cases", status_code=202, dependencies=[Depends(auth)])
def create_case(files: list[UploadFile] = File(...),
                idempotency_key: str | None = Header(None)):
    if idempotency_key and (old := find_by_key(idempotency_key)):
        return {"case_id": old.id, "status": old.status}
    if len(files) > settings.max_files:
        raise HTTPException(413, "Too many files")

    checked = [(f, inspect(f)) for f in files]  # validate all before storing any
    case_id = str(uuid.uuid4())
    docs = []
    for f, (ctype, ext, size, sha) in checked:
        doc_id = str(uuid.uuid4())
        key = f"cases/{case_id}/{doc_id}.{ext}"  # never use the client filename
        put(key, f.file, ctype)
        docs.append(Document(id=doc_id, case_id=case_id, object_key=key,
                             original_name=f.filename or "", content_type=ctype,
                             size=size, sha256=sha))
    try:
        with Session.begin() as db:
            db.add(Case(id=case_id, idempotency_key=idempotency_key))
            db.flush()
            db.add_all(docs)
    except IntegrityError:
        if idempotency_key and (old := find_by_key(idempotency_key)):
            return {"case_id": old.id, "status": old.status}
        raise

    try:
        process_case.delay(case_id)
        with Session.begin() as db:
            db.get(Case, case_id).queued_at = func.now()
    except Exception:
        pass  # case is saved; the sweeper re-queues it (log this)
    return {"case_id": case_id, "status": "RECEIVED"}

@app.get("/v1/cases/{case_id}", dependencies=[Depends(auth)])
def get_case(case_id: str):
    with Session() as db:
        case = db.get(Case, case_id)
        if not case:
            raise HTTPException(404, "Case not found")
        return {"case_id": case.id, "status": case.status}