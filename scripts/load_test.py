
import argparse
import asyncio
import math
import random

from datetime import timedelta

import httpx

from common.flights import AIRPORTS, START_DATE, DAYS


def search_params(rng):
    origin, destination = rng.sample(AIRPORTS, 2)

    flight_date = START_DATE + timedelta(
        days=rng.randrange(DAYS)
    )

    return {
        "origin": origin,
        "destination": destination,
        "date": flight_date.isoformat()
    }


def percentile(values, p):
    ordered = sorted(values)
    index = math.ceil(p / 100 * len(ordered)) - 1
    return ordered[index]


async def send_request(client, path, results, timeout, params=None):
    loop = asyncio.get_running_loop()
    started = loop.time()

    error = False

    try:
        async with asyncio.timeout(timeout):
            response = await client.get(
                path,
                params=params
            )

            error = response.status_code >= 400

    except (httpx.RequestError, TimeoutError):
        error = True

    finished = loop.time()

    results.append({
        "started": started,
        "finished": finished,
        "latency": (finished - started) * 1000,
        "error": error
    })


async def closed_worker(client, results, end, timeout, seed):
    rng = random.Random(seed)
    loop = asyncio.get_running_loop()

    while loop.time() < end:
        await send_request(
            client,
            "/search",
            results,
            timeout,
            search_params(rng)
        )


async def open_loop(client, results, start, end, rate, timeout):
    loop = asyncio.get_running_loop()

    arrival_rng = random.Random(43)
    params_rng = random.Random(42)

    tasks = []

    next_at = start + arrival_rng.expovariate(rate)

    while next_at < end:
        await asyncio.sleep(
            max(0, next_at - loop.time())
        )

        if loop.time() >= end:
            break

        task = asyncio.create_task(
            send_request(
                client,
                "/search",
                results,
                timeout,
                search_params(params_rng)
            )
        )

        tasks.append(task)

        next_at += arrival_rng.expovariate(rate)

    await asyncio.gather(*tasks)


async def health_loop(client, results, start, end, timeout):
    loop = asyncio.get_running_loop()

    tasks = []
    next_at = start

    while next_at < end:
        await asyncio.sleep(
            max(0, next_at - loop.time())
        )

        if loop.time() >= end:
            break

        task = asyncio.create_task(
            send_request(
                client,
                "/health",
                results,
                timeout
            )
        )

        tasks.append(task)

        next_at += 0.1

    await asyncio.gather(*tasks)


def print_stats(name, results, start, end):
    measured = [
        r for r in results
        if start <= r["started"] < end
    ]

    completed = [
        r for r in results
        if start <= r["finished"] < end
    ]

    duration = end - start

    print(f"\n{name}")

    if not measured:
        print("Нет запросов для анализа")
        return

    latencies = [r["latency"] for r in measured]
    errors = sum(r["error"] for r in measured)

    successful = sum(
        not r["error"] for r in completed
    )

    print(f"Запросов: {len(measured)}")
    print(f"Отправлено запросов/с: {len(measured) / duration:.2f}")
    print(f"Завершено запросов/с: {len(completed) / duration:.2f}")
    print(f"Успешных запросов/с: {successful / duration:.2f}")

    print(f"p50, мс: {percentile(latencies, 50):.2f}")
    print(f"p95, мс: {percentile(latencies, 95):.2f}")
    print(f"p99, мс: {percentile(latencies, 99):.2f}")
    print(f"Макс., мс: {max(latencies):.2f}")

    print(f"Ошибки, %: {errors / len(measured) * 100:.2f}")


async def main(args):
    search_results = []
    health_results = []

    loop = asyncio.get_running_loop()

    limits = httpx.Limits(
        max_connections=None,
        max_keepalive_connections=100
    )

    print(f"Режим: {args.mode}")

    if args.mode == "closed":
        print(f"Клиентов: {args.clients}")
    else:
        print(f"Интенсивность: {args.rate} запросов/с")

    print(f"Прогрев: {args.warmup} с")
    print(f"Длительность замера: {args.duration} с")
    print(f"Тайм-аут: {args.timeout} с")

    async with (
        httpx.AsyncClient(
            base_url=args.url,
            limits=limits,
            timeout=None,
            trust_env=False
        ) as search_client,
        httpx.AsyncClient(
            base_url=args.url,
            limits=limits,
            timeout=None,
            trust_env=False
        ) as health_client
    ):
        start = loop.time()
        measure_start = start + args.warmup
        end = measure_start + args.duration

        if args.mode == "closed":
            workers = [
                closed_worker(
                    search_client,
                    search_results,
                    end,
                    args.timeout,
                    42 + i
                )
                for i in range(args.clients)
            ]
        else:
            workers = [
                open_loop(
                    search_client,
                    search_results,
                    start,
                    end,
                    args.rate,
                    args.timeout
                )
            ]

        await asyncio.gather(
            *workers,
            health_loop(
                health_client,
                health_results,
                start,
                end,
                args.timeout
            )
        )

    print_stats(
        "GET /search",
        search_results,
        measure_start,
        end
    )

    print_stats(
        "GET /health",
        health_results,
        measure_start,
        end
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--mode",
        choices=["closed", "open"],
        required=True
    )

    parser.add_argument("--clients", type=int, default=1)
    parser.add_argument("--rate", type=float, default=5)
    parser.add_argument("--duration", type=float, default=60)
    parser.add_argument("--warmup", type=float, default=10)
    parser.add_argument("--timeout", type=float, default=30)

    parser.add_argument(
        "--url",
        default="http://127.0.0.1:8000"
    )

    args = parser.parse_args()

    if (
        args.clients < 1
        or args.rate <= 0
        or args.duration <= 0
        or args.warmup < 0
        or args.timeout <= 0
    ):
        parser.error("Некорректные параметры нагрузки")

    asyncio.run(main(args))
