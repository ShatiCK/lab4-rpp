
from datetime import timedelta

from sqlalchemy import select, func
from sqlalchemy.dialects.postgresql import insert

from common.db import engine, flights, create_tables

from common.flights import (
    START_DATE,
    DAYS,
    FLIGHTS_PER_DAY,
    flights_for_day
)

def seed_database():
    create_tables()

    with engine.begin() as conn:

        for day in range(DAYS):

            current_date = START_DATE + timedelta(days=day)

            records = flights_for_day(current_date)

            statement = insert(flights).on_conflict_do_nothing(
                constraint="uq_flight"
            )

            conn.execute(statement, records)

            print(
                f"{current_date}: "
                f"обработано {len(records)} рейсов"
            )

    with engine.connect() as conn:

        total = conn.execute(
            select(func.count()).select_from(flights)
        ).scalar_one()

    print(f"\nОжидаемое количество: {DAYS * FLIGHTS_PER_DAY}")
    print(f"Количество записей в базе: {total}")


if __name__ == "__main__":
    seed_database()
