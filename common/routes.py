
from collections import defaultdict
from datetime import timedelta
from heapq import nsmallest


MIN_TRANSFER = timedelta(hours=1)
MAX_TRANSFER = timedelta(hours=6)
MAX_ROUTES = 20


def can_connect(first, second):
    waiting = second["departure"] - first["arrival"]

    return (
        first["destination"] == second["origin"]
        and MIN_TRANSFER <= waiting <= MAX_TRANSFER
    )


def make_route(legs):
    return {
        "flights": legs,
        "total_price": sum(f["price"] for f in legs),
        "transfers": len(legs) - 1
    }


def build_routes(flights, origin, destination, flight_date):
    by_origin = defaultdict(list)
    by_pair = defaultdict(list)

    for flight in flights:
        if flight["departure"].date() != flight_date:
            continue

        if flight["origin"] == flight["destination"]:
            continue

        by_origin[flight["origin"]].append(flight)

        pair = (flight["origin"], flight["destination"])
        by_pair[pair].append(flight)

    def candidates():
        for first in by_origin[origin]:

            airport1 = first["destination"]

            # Прямой маршрут
            if airport1 == destination:
                yield make_route([first])
                continue

            for second in by_origin[airport1]:

                airport2 = second["destination"]

                if airport2 in (origin, airport1):
                    continue

                if not can_connect(first, second):
                    continue

                # Маршрут с одной пересадкой
                if airport2 == destination:
                    yield make_route([first, second])
                    continue

                # Маршрут с двумя пересадками
                for third in by_pair[(airport2, destination)]:

                    if can_connect(second, third):
                        yield make_route([first, second, third])

    return nsmallest(
        MAX_ROUTES,
        candidates(),
        key=lambda route: route["total_price"]
    )
