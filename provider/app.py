
import os
import random
import asyncio

from datetime import date
from fastapi import FastAPI, HTTPException
from common.flights import flights_for_day
app = FastAPI()
CARRIER = os.environ["CARRIER"]
DELAY_MS = int(os.environ["DELAY_MS"])
JITTER = float(os.environ["JITTER"])
ERROR_RATE = float(os.environ["ERROR_RATE"])
SLOW_RATE = float(os.environ["SLOW_RATE"])
FLIGHTS_PER_DAY = int(os.environ["FLIGHTS_PER_DAY"])


@app.get("/flights")
async def get_flights(date: date):
    chance = random.random()

    delay = random.uniform(
        DELAY_MS * (1 - JITTER),
        DELAY_MS * (1 + JITTER)
    ) / 1000

    if chance < ERROR_RATE:
        await asyncio.sleep(delay)

        raise HTTPException(
            status_code=500,
            detail="Ошибка поставщика"
        )

    if chance < ERROR_RATE + SLOW_RATE:
        delay = 3.0

    await asyncio.sleep(delay)

    return {
        "flights": flights_for_day(
            flight_date=date,
            carrier=CARRIER,
            count=FLIGHTS_PER_DAY
        )
    }


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "carrier": CARRIER
    }
