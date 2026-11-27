
import os

from datetime import datetime, time, timedelta
from sqlalchemy import select
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import create_async_engine
from common.db import flights


def make_async_engine():
    database_url = os.getenv(
        "DATABASE_URL",
        "postgresql+psycopg://flights:dev_password@localhost:5432/flights"
    )

    url = make_url(database_url).set(
        drivername="postgresql+asyncpg"
    )

    return create_async_engine(url)


async def load_db_flights_async(engine, flight_date):
    start = datetime.combine(flight_date, time.min)
    end = start + timedelta(days=1)

    statement = select(flights).where(
        flights.c.departure >= start,
        flights.c.departure < end
    )

    async with engine.connect() as conn:
        result = await conn.execute(statement)

        return [
            dict(row)
            for row in result.mappings()
        ]
