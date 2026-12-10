"""Entrypoint: python -m diagnostico.notifications_worker (explicit operator configuration)."""

import asyncio
import logging
import os

import httpx

from diagnostico.infrastructure.notifications.novu_account_decision import (
    NovuAccountDecisionProvider,
)
from diagnostico.infrastructure.notifications.novu_password_changed import (
    NovuPasswordChangedProvider,
)
from diagnostico.infrastructure.notifications.novu_provider import NovuNotificationProvider
from diagnostico.infrastructure.notifications.postgres_data import (
    PostgresAccountDecisionData,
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
        # HU_NTP_42: correos de cuenta aprobada (C-W03) y rechazada (C-W04).
        decision_provider = None
        if os.getenv("NOVU_ACCOUNT_APPROVED_WORKFLOW_ID") and os.getenv("NOVU_ACCOUNT_REJECTED_WORKFLOW_ID"):
            decision_provider = NovuAccountDecisionProvider(
                client,
                api_key=os.environ["NOVU_API_KEY"],
                approved_workflow_id=os.environ["NOVU_ACCOUNT_APPROVED_WORKFLOW_ID"],
                rejected_workflow_id=os.environ["NOVU_ACCOUNT_REJECTED_WORKFLOW_ID"],
                login_url=os.getenv("WEB_LOGIN_URL", "http://localhost:3000/login"),
                base_url=os.getenv("NOVU_BASE_URL", "https://api.novu.co"),
            )
        # HU_NTP_03: «Su contraseña fue cambiada» (C-02 / C-W02).
        changed_provider = None
        if os.getenv("NOVU_PASSWORD_CHANGED_WORKFLOW_ID"):
            changed_provider = NovuPasswordChangedProvider(
                client,
                api_key=os.environ["NOVU_API_KEY"],
                workflow_id=os.environ["NOVU_PASSWORD_CHANGED_WORKFLOW_ID"],
                recover_url=os.getenv("WEB_RECOVER_URL", "http://localhost:3000/recuperar"),
                base_url=os.getenv("NOVU_BASE_URL", "https://api.novu.co"),
            )
        app = create_worker(
            conninfo=conninfo,
            data=PostgresRegistrationNotificationData(conninfo),
            provider=provider,
            decision_data=PostgresAccountDecisionData(conninfo),
            decision_provider=decision_provider,
            password_changed_provider=changed_provider,
        )
        async with app.open_async():
            await app.run_worker_async(queues=["notifications"], concurrency=1, delete_jobs="never")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(main())
