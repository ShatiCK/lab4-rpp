
import os
import time
import asyncio
import httpx
from contextlib import asynccontextmanager
from datetime import date as Date, datetime
from fastapi import FastAPI, HTTPException, Response, Request
from common.db_async import make_async_engine, load_db_flights_async
from common.flights import AIRPORTS
from common.routes import build_routes


PROVIDERS = {
    "P1": os.getenv("PROVIDER_1_URL", "http://localhost:8001"),
    "P2": os.getenv("PROVIDER_2_URL", "http://localhost:8002"),
    "P3": os.getenv("PROVIDER_3_URL", "http://localhost:8003")
}

PROVIDER_TIMEOUT = 2.0
RETRY_DELAY = 0.2


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.engine = make_async_engine()

    try:
        async with httpx.AsyncClient(
            timeout=None,
            limits=httpx.Limits(
                max_connections=300,
                max_keepalive_connections=100
            )
        ) as client:
            app.state.client = client
            yield
    finally:
        await app.state.engine.dispose()


app = FastAPI(lifespan=lifespan)


async def provider_async(client, url, flight_date):
    loop = asyncio.get_running_loop()
    deadline = loop.time() + PROVIDER_TIMEOUT

    try:
        async with asyncio.timeout(PROVIDER_TIMEOUT):
            for attempt in range(2):
                try:
                    response = await client.get(
                        f"{url}/flights",
                        params={
                            "date": flight_date.isoformat()
                        }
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

                    if loop.time() >= deadline:
                        return None

                    return records

                except (
                    httpx.HTTPError,
                    KeyError,
                    ValueError,
                    TypeError
                ):
                    if attempt == 1:
                        return None

                    if deadline - loop.time() <= RETRY_DELAY:
                        return None

                    await asyncio.sleep(RETRY_DELAY)

    except TimeoutError:
        return None

    return None


@app.get("/search")
async def search(
    origin: str,
    destination: str,
    date: Date,
    response: Response,
    request: Request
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

    engine = request.app.state.engine
    client = request.app.state.client

    results = await asyncio.gather(
        load_db_flights_async(engine, date),
        *(
            provider_async(client, url, date)
            for url in PROVIDERS.values()
        ),
        return_exceptions=True
    )

    own_flights = results[0]

    if isinstance(own_flights, BaseException):
        raise own_flights

    all_flights = list(own_flights)
    failed_providers = []

    for carrier, records in zip(
        PROVIDERS.keys(),
        results[1:]
    ):
        if isinstance(records, asyncio.CancelledError):
            raise records

        if records is None or isinstance(records, Exception):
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
        "version": 3
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "version": 3
    }
