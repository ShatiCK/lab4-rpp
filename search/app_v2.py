
import os
import time
import requests

from datetime import date as Date, datetime
from fastapi import FastAPI, HTTPException, Response

from common.db import load_db_flights
from common.flights import AIRPORTS
from common.routes import build_routes


app = FastAPI()

PROVIDERS = {
    "P1": os.getenv("PROVIDER_1_URL", "http://localhost:8001"),
    "P2": os.getenv("PROVIDER_2_URL", "http://localhost:8002"),
    "P3": os.getenv("PROVIDER_3_URL", "http://localhost:8003")
}

PROVIDER_TIMEOUT = 2.0
RETRY_DELAY = 0.2


def provider_sync(url, flight_date):
    deadline = time.monotonic() + PROVIDER_TIMEOUT

    for attempt in range(2):
        remaining = deadline - time.monotonic()

        if remaining <= 0:
            return None

        try:
            response = requests.get(
                f"{url}/flights",
                params={"date": flight_date.isoformat()},
                timeout=remaining
            )

            response.raise_for_status()

            records = response.json()["flights"]

            for flight in records:
                flight["departure"] = datetime.fromisoformat(
                    flight["departure"]
                )
                flight["arrival"] = datetime.fromisoformat(
                    flight["arrival"]
                )

            if time.monotonic() >= deadline:
                return None

            return records

        except (
            requests.RequestException,
            KeyError,
            ValueError,
            TypeError
        ):
            if attempt == 1:
                return None

            remaining = deadline - time.monotonic()

            if remaining <= RETRY_DELAY:
                return None

            time.sleep(RETRY_DELAY)

    return None


@app.get("/search")
async def search(
    origin: str,
    destination: str,
    date: Date,
    response: Response
):
    started = time.monotonic()

    origin = origin.upper()
    destination = destination.upper()

    if origin not in AIRPORTS or destination not in AIRPORTS:
        raise HTTPException(
            status_code=400,
            detail="Неизвестный аэропорт"
        )

    if origin == destination:
        raise HTTPException(
            status_code=400,
            detail="Аэропорты должны различаться"
        )

    own_flights = load_db_flights(date)

    all_flights = list(own_flights)
    failed_providers = []

    for carrier, url in PROVIDERS.items():
        records = provider_sync(url, date)

        if records is None:
            failed_providers.append(carrier)
        else:
            all_flights.extend(records)

    unavailable = (
        not own_flights
        and len(failed_providers) == len(PROVIDERS)
    )

    if unavailable:
        response.status_code = 503
        routes = []
    else:
        routes = build_routes(
            all_flights,
            origin,
            destination,
            date
        )

    return {
        "routes": routes,
        "failed_providers": failed_providers,
        "temporarily_unavailable": unavailable,
        "processing_time_ms": round(
            (time.monotonic() - started) * 1000, 2
        ),
        "version": 2
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": 2
    }