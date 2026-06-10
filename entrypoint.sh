#!/bin/sh
set -e

echo "Running database migrations..."
python -c "
from alembic.command import upgrade as alembic_upgrade, stamp as alembic_stamp
from alembic.config import Config as AlembicConfig
from bot.database.session import engine
from sqlalchemy import text as sa_text

alembic_cfg = AlembicConfig('alembic.ini')
try:
    alembic_upgrade(alembic_cfg, 'head')
except Exception as e:
    err_str = str(e)
    if \"Can't locate revision\" in err_str and 'identified by' in err_str:
        print(f'Stale alembic_version detected, resetting: {e}')
        with engine.connect() as conn:
            conn.execute(sa_text('DROP TABLE IF EXISTS alembic_version'))
            conn.commit()
        alembic_stamp(alembic_cfg, '34d9c1e2a617')
        alembic_upgrade(alembic_cfg, 'head')
    else:
        raise
print('Migrations complete.')
"

echo "Starting bot..."
exec python -m bot.main "$@"
