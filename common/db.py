
import os
from sqlalchemy import (
    create_engine,
    MetaData,
    Table,
    Column,
    Integer,
    String,
    DateTime,
    Index,
    UniqueConstraint,
)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql+psycopg://flights:dev_password@localhost:5432/flights"
)

engine = create_engine(DATABASE_URL)
metadata = MetaData()
flights = Table(
    "flights",
    metadata,
    Column("id", Integer, primary_key=True),
    Column("carrier", String(10), nullable=False),
    Column("flight_number", String(20), nullable=False),
    Column("origin", String(3), nullable=False),
    Column("destination", String(3), nullable=False),
    Column("departure", DateTime, nullable=False),
    Column("arrival", DateTime, nullable=False),
    Column("price", Integer, nullable=False),
    UniqueConstraint(
        "carrier",
        "flight_number",
        "departure",
        name="uq_flight"
    )
)
Index("idx_flights_date", flights.c.departure)

def create_tables():
    metadata.create_all(engine)


from datetime import datetime, time, timedelta
from sqlalchemy import select


def load_db_flights(flight_date):
    start = datetime.combine(flight_date, time.min)
    end = start + timedelta(days=1)

    statement = select(flights).where(
        flights.c.departure >= start,
        flights.c.departure < end
    )

    with engine.connect() as conn:
        result = conn.execute(statement)

        return [
            dict(row)
            for row in result.mappings()
        ]
