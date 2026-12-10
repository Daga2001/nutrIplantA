"""HU_NTP_42: correo de cuenta aprobada (C-W03) o rechazada (C-W04) desde el worker."""
import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from diagnostico.domain.providers.i_account_decision import AccountDecisionNotice
from diagnostico.domain.providers.notification_failures import (
    PermanentNotificationError,
    TransientNotificationError,
)
from diagnostico.domain.services.account_decision_notification_service import (
    AccountDecisionNotificationService,
)
from diagnostico.infrastructure.notifications.novu_account_decision import (
    NovuAccountDecisionProvider,
)


def notice(**change) -> AccountDecisionNotice:
    base = {"decision_id": 7, "user_id": uuid4(), "full_name": "Óscar Lemos", "email": "oscar@correo.com",
            "decision": "RECHAZADA", "reason": "No pertenece a un grupo vinculado.",
            "decided_at": datetime(2026, 12, 10, 15, tzinfo=UTC)}
    return AccountDecisionNotice(**{**base, **change})


class Data:
    def __init__(self, value):
        self.value = value

    async def read_decision(self, decision_id):
        return self.value


class Recorder:
    def __init__(self):
        self.sent = []

    async def account_decision(self, value):
        self.sent.append(value)


@pytest.mark.asyncio
async def test_envia_si_hay_correo_y_no_si_no_lo_hay():
    provider = Recorder()
    await AccountDecisionNotificationService(Data(notice()), provider).deliver(7)
    await AccountDecisionNotificationService(Data(notice(email=None)), provider).deliver(8)
    await AccountDecisionNotificationService(Data(notice(email="  ")), provider).deliver(9)
    await AccountDecisionNotificationService(Data(None), provider).deliver(10)
    await AccountDecisionNotificationService(Data(notice()), None).deliver(11)
    assert [n.decision_id for n in provider.sent] == [7]
    assert provider.sent[0].first_name == "Óscar"


def provider(handler) -> NovuAccountDecisionProvider:
    return NovuAccountDecisionProvider(
        httpx.AsyncClient(transport=httpx.MockTransport(handler)), api_key="k",
        approved_workflow_id="cuenta-aprobada", rejected_workflow_id="cuenta-rechazada",
        login_url="https://nutriplanta.univalle.edu.co/login",
    )


@pytest.mark.asyncio
async def test_novu_recibe_flujo_destinatario_motivo_y_enlace():
    seen = {}

    def handler(request):
        seen.update(json.loads(request.content))
        seen["idem"] = request.headers["Idempotency-Key"]
        return httpx.Response(201)

    rejected = notice()
    await provider(handler).account_decision(rejected)
    assert seen["name"] == "cuenta-rechazada"
    assert seen["to"] == {"subscriberId": str(rejected.user_id), "email": "oscar@correo.com"}
    assert seen["payload"]["reason"] == "No pertenece a un grupo vinculado."
    assert seen["payload"]["name"] == "Óscar"
    assert seen["payload"]["loginUrl"].endswith("/login")
    assert seen["transactionId"] == "account-decision:7" and seen["idem"] == "ad:v1:7"
    await provider(handler).account_decision(notice(decision="APROBADA", reason=None))
    assert seen["name"] == "cuenta-aprobada"


@pytest.mark.asyncio
@pytest.mark.parametrize("status,error", [(503, TransientNotificationError), (429, TransientNotificationError),
                                          (409, TransientNotificationError), (400, PermanentNotificationError)])
async def test_novu_clasifica_fallas(status, error):
    with pytest.raises(error):
        await provider(lambda r: httpx.Response(status)).account_decision(notice())


@pytest.mark.asyncio
async def test_novu_sin_red_o_datos_incompletos():
    def down(request):
        raise httpx.ConnectError("down")

    with pytest.raises(TransientNotificationError):
        await provider(down).account_decision(notice())
    with pytest.raises(PermanentNotificationError):
        await provider(lambda r: httpx.Response(201)).account_decision(notice(decision="OTRA"))
    with pytest.raises(ValueError):
        NovuAccountDecisionProvider(httpx.AsyncClient(), api_key="", approved_workflow_id="a",
                                    rejected_workflow_id="b", login_url="x")
    with pytest.raises(ValueError):
        NovuAccountDecisionProvider(httpx.AsyncClient(), api_key="k", approved_workflow_id="a",
                                    rejected_workflow_id="b", login_url="x", base_url="https://otro")
