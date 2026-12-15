"""Versiones en memoria de los repositorios del inicio de sesión, para pruebas rápidas."""
from datetime import datetime
from uuid import UUID

from auth.domain.models.login import LoginAttemptState, LoginChallenge, LoginClient, LoginOutcome
from auth.domain.repositories.i_login_security import (
    ILoginAttemptRepository,
    ILoginChallengeRepository,
    ILoginEventRepository,
    ITransaction,
)


class InMemoryLoginAttemptRepository(ILoginAttemptRepository):
    def __init__(self) -> None:
        self.states: dict[str, LoginAttemptState] = {}

    async def get(self, key: str) -> LoginAttemptState:
        state = self.states.get(key)
        return LoginAttemptState(key, state.failed_count, state.locked_until) if state else LoginAttemptState(key)

    async def register_failure(
        self, key: str, now: datetime, threshold: int, lock_until: datetime
    ) -> LoginAttemptState:
        state = self.states.setdefault(key, LoginAttemptState(key))
        if state.failed_count + 1 >= threshold:
            state.failed_count, state.locked_until = 0, lock_until
        else:
            state.failed_count, state.locked_until = state.failed_count + 1, None
        return LoginAttemptState(key, state.failed_count, state.locked_until)

    async def reset(self, key: str) -> None:
        self.states.pop(key, None)


class InMemoryLoginEventRepository(ILoginEventRepository):
    def __init__(self) -> None:
        self.events: list[tuple[UUID | None, LoginClient, LoginOutcome, datetime]] = []

    async def add(self, user_id: UUID | None, client: LoginClient, outcome: LoginOutcome, at: datetime) -> None:
        self.events.append((user_id, client, outcome, at))


class InMemoryLoginChallengeRepository(ILoginChallengeRepository):
    def __init__(self) -> None:
        self.items: dict[UUID, LoginChallenge] = {}

    async def save(self, challenge: LoginChallenge) -> None:
        self.items[challenge.id] = challenge

    async def get(self, challenge_id: UUID) -> LoginChallenge | None:
        return self.items.get(challenge_id)


class NoopTransaction(ITransaction):
    def __init__(self) -> None:
        self.commits = 0

    async def commit(self) -> None:
        self.commits += 1
