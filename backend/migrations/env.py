from alembic import context
from app.db import engine, Base
from app import models  # register metadata

if context.is_offline_mode():
    context.configure(url=engine.url, target_metadata=Base.metadata, literal_binds=True, compare_type=True)
    with context.begin_transaction(): context.run_migrations()
else:
    connection = context.config.attributes.get('connection')
    def run(conn):
        context.configure(connection=conn, target_metadata=Base.metadata, compare_type=True, render_as_batch=conn.dialect.name=='sqlite')
        with context.begin_transaction(): context.run_migrations()
    if connection is not None: run(connection)
    else:
        with engine.connect() as conn: run(conn)
