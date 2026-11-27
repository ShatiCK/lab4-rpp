
import random
from datetime import date, datetime, time, timedelta
AIRPORTS = [
    "SVO", "DME", "VKO", "LED", "KZN",
    "SVX", "OVB", "KJA", "IKT", "KHV",
    "VVO", "AER", "ROV", "UFA", "KUF",
    "OMS", "CEK", "PEE", "TJM", "TOF",
    "BAX", "KEJ", "NOZ", "MRV", "STW",
    "ASF", "VOG", "KGD", "ARH", "MMK"
]
START_DATE = date(2026, 12, 1)
DAYS = 120
FLIGHTS_PER_DAY = 1500
def flights_for_day(
    flight_date: date,
    carrier: str = "OWN",
    count: int = FLIGHTS_PER_DAY
):
    rng = random.Random(
        f"{carrier}-{flight_date.isoformat()}"
    )

    result = []

    for i in range(1, count + 1):

        origin, destination = rng.sample(AIRPORTS, 2)

        departure = datetime.combine(
            flight_date,
            time.min
        ) + timedelta(
            minutes=rng.randint(0, 1439)
        )

        duration = rng.randint(60, 360)

        arrival = departure + timedelta(
            minutes=duration
        )

        flight = {
            "carrier": carrier,
            "flight_number": f"{carrier}{i:04d}",
            "origin": origin,
            "destination": destination,
            "departure": departure,
            "arrival": arrival,
            "price": rng.randint(1000, 20000)
        }

        result.append(flight)
    return result
