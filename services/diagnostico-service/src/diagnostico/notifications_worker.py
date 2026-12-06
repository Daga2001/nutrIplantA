"""Entrypoint: python -m diagnostico.notifications_worker (explicit operator configuration)."""

import asyncio
import logging
import os

import httpx

from diagnostico.infrastructure.notifications.novu_provider import NovuNotificationProvider
from diagnostico.infrastructure.notifications.postgres_data import (
    PostgresRegistrationNotificationData,
)
from diagnostico.infrastructure.notifications.worker import create_worker


async def main() -> None:
    required = ("NOTIFICATION_DATABASE_URL", "NOVU_API_KEY", "NOVU_RESEARCHER_PENDING_WORKFLOW_ID")
    if any(not os.getenv(name) for name in required):
        raise RuntimeError(
            "Explicit restricted notification database and authorized Novu configuration required"
        )
    conninfo = os.environ["NOTIFICATION_DATABASE_URL"]
    async with httpx.AsyncClient() as client:
        provider = NovuNotificationProvider(
            client,
            api_key=os.environ["NOVU_API_KEY"],
            workflow_id=os.environ["NOVU_RESEARCHER_PENDING_WORKFLOW_ID"],
            base_url=os.getenv("NOVU_BASE_URL", "https://api.novu.co"),
        )
        app = create_worker(
            conninfo=conninfo,
            data=PostgresRegistrationNotificationData(conninfo),
            provider=provider,
        )
        async with app.open_async():
            await app.run_worker_async(queues=["notifications"], concurrency=1, delete_jobs="never")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
