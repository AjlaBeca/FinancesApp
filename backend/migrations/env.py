from alembic import context
from contextlib import nullcontext
from app.database import engine, Base
from app import models

supplied_connection = context.config.attributes.get('connection')
with nullcontext(supplied_connection) if supplied_connection is not None else engine.connect() as connection:
    if connection.dialect.name == 'sqlite':
        # SQLite table-rebuild migrations require this on their dedicated connection.
        connection.exec_driver_sql('PRAGMA foreign_keys=OFF')
        connection.commit()
    context.configure(connection=connection, target_metadata=Base.metadata, render_as_batch=True)
    with context.begin_transaction():
        context.run_migrations()
    if connection.dialect.name == 'sqlite':
        if connection.exec_driver_sql('PRAGMA foreign_key_check').fetchone():
            raise RuntimeError('Migration left broken database references')
        connection.commit()
        connection.exec_driver_sql('PRAGMA foreign_keys=ON')
