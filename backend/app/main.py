from contextlib import asynccontextmanager
from pathlib import Path
from alembic.config import Config
from alembic import command
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from .database import SessionLocal
from .seed import foundation
from .api import router

@asynccontextmanager
async def lifespan(app):
    command.upgrade(Config(str(Path(__file__).resolve().parents[1]/'alembic.ini')), 'head')
    with SessionLocal() as db: foundation(db)
    yield

app = FastAPI(title='Finances · Household API', version='1.0.0', lifespan=lifespan)
app.include_router(router)

@app.exception_handler(IntegrityError)
async def integrity_error(request: Request, exc: IntegrityError):
    return JSONResponse(status_code=409,content={'detail':'This record conflicts with an existing entry or is still referenced. Edit or archive it instead.'})


@app.get('/api/__browser/config')
def browser_settings():
    from .browser_lifetime import browser_config
    return JSONResponse(browser_config('/api/__browser/lease'), headers={'Cache-Control':'no-store'})


@app.post('/api/__browser/lease')
async def browser_lease(request: Request):
    import asyncio
    import json
    from fastapi.responses import Response
    from .browser_lifetime import relay_browser
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 1024: return Response(status_code=400)
    try: data = json.loads(body)
    except (ValueError, UnicodeDecodeError): return Response(status_code=400)
    status = await asyncio.to_thread(relay_browser, data)
    return Response(status_code=status)
