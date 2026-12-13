"""Ручной запуск сбора: python -m app.collector"""
import asyncio

from app.tasks.collect import run_collection


def main() -> None:
    print(asyncio.run(run_collection()))


if __name__ == "__main__":
    main()
