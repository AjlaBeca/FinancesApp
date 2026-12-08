from pathlib import Path
from PyInstaller.utils.hooks import collect_data_files

root = Path(SPECPATH)
migrations = root / 'backend/migrations'
migration_files = [
    (str(file), str(file.parent.relative_to(migrations.parent)))
    for file in sorted(migrations.rglob('*.py'))
]
analysis = Analysis(
    [str(root / 'launch.pyw')],
    pathex=[str(root / 'backend')],
    datas=[
        (str(root / 'desktop-build'), 'desktop-build'),
        (str(root / 'backend/alembic.ini'), '.'),
        (str(root / 'static/together.ico'), 'static'),
        *migration_files,
        *collect_data_files('webview'),
    ],
    hiddenimports=['app.models', 'uvicorn.logging', 'uvicorn.loops.auto',
                   'uvicorn.protocols.http.auto', 'uvicorn.protocols.websockets.auto',
                   'uvicorn.lifespan.on', 'webview.platforms.winforms',
                   'webview.platforms.edgechromium'],
)
pyz = PYZ(analysis.pure)
exe = EXE(
    pyz, analysis.scripts, [], exclude_binaries=True, name='Finances',
    console=False, icon=str(root / 'static/together.ico'), upx=False,
)
release = COLLECT(exe, analysis.binaries, analysis.datas, name='Finances', upx=False)
