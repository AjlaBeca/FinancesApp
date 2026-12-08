"""Isolated, automatically disposed database for browser integration tests."""
import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory(prefix='together-e2e-') as directory:
    os.environ['DATABASE_URL'] = f'sqlite:///{Path(directory)/"test.db"}'
    from alembic import command
    from alembic.config import Config
    from app.database import SessionLocal, engine
    from app.seed import demo
    import uvicorn
    command.upgrade(Config(str(Path(__file__).resolve().parents[1]/'alembic.ini')), 'head')
    with SessionLocal() as db: demo(db)
    try:
        if '--desktop' in sys.argv:
            from desktop import create_desktop_app
            application = create_desktop_app()
        else:
            application = 'app.main:app'
        uvicorn.run(application, host='127.0.0.1', port=8001, log_level='warning')
    finally:
        engine.dispose()
