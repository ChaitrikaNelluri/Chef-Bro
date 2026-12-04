"""Test harness.

A single SQLite file per session (StaticPool) so API calls and services share one database.
The real seed data is loaded so tests exercise the same composition table and recipes the app
ships with. No external service is contacted: AI is faked, FCM is not configured (and the tests
assert that behaves as documented).
"""

from __future__ import annotations

import os
import uuid

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("DATABASE_URL", "sqlite+aiosqlite:///./var/test_suite.db")
os.environ.setdefault("JWT_SECRET", "test-secret-0123456789abcdefghijklmnop")
os.environ.setdefault("AI_PROVIDER", "none")
os.environ.setdefault("EMBEDDING_PROVIDER", "local")
os.environ.setdefault("RATE_LIMIT_ENABLED", "false")
os.environ.setdefault("FCM_CREDENTIALS_FILE", "")

import pytest  # noqa: E402
import pytest_asyncio  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine  # noqa: E402
from sqlalchemy.pool import StaticPool  # noqa: E402

from app.core.config import settings  # noqa: E402
from app.core.db import Base, get_session  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.main import create_app  # noqa: E402
from app.seed import seed_foods, seed_recipes  # noqa: E402

TEST_DB = "sqlite+aiosqlite://"


@pytest_asyncio.fixture(scope="session")
async def engine():
    engine = create_async_engine(
        TEST_DB,
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        await seed_foods(session)
        await seed_recipes(session)
    yield engine
    await engine.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def db_session(session_factory):
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def app(engine, session_factory, monkeypatch):
    application = create_app()

    async def override_session():
        async with session_factory() as session:
            try:
                yield session
            except Exception:
                await session.rollback()
                raise

    application.dependency_overrides[get_session] = override_session
    # Streaming uses its own session factory; point it at the test database too.
    monkeypatch.setattr("app.services.chat.SessionLocal", session_factory)
    monkeypatch.setattr("app.main.SessionLocal", session_factory)
    return application


@pytest_asyncio.fixture
async def client(app):
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


@pytest_asyncio.fixture
async def make_user(client):
    async def _make(email: str | None = None, password: str = "saffron123", name: str = "Test Cook"):
        email = email or f"user-{uuid.uuid4().hex[:10]}@example.com"
        response = await client.post(
            "/api/v1/auth/register",
            json={"email": email, "password": password, "display_name": name},
        )
        assert response.status_code == 201, response.text
        body = response.json()
        return {
            "email": email,
            "password": password,
            "token": body["tokens"]["access_token"],
            "refresh": body["tokens"]["refresh_token"],
            "id": body["user"]["id"],
            "headers": {"Authorization": f"Bearer {body['tokens']['access_token']}"},
        }

    return _make


@pytest.fixture
def ai_enabled(monkeypatch):
    monkeypatch.setattr(settings, "ai_provider", "openai")
    monkeypatch.setattr(settings, "openai_api_key", "test-key")


class FakeProvider:
    """Scripted provider: returns queued completions, records the messages it saw."""

    model = "fake-model"

    def __init__(self, script: list[dict]):
        self.script = list(script)
        self.seen: list[list] = []

    def _next(self) -> dict:
        return self.script.pop(0) if self.script else {"text": "Done.", "tool_calls": []}

    async def complete(self, messages, tools=None):  # noqa: ANN001
        from app.ai.provider import Completion

        self.seen.append(list(messages))
        step = self._next()
        return Completion(
            content=step.get("text", ""),
            tool_calls=step.get("tool_calls", []),
            prompt_tokens=10,
            completion_tokens=5,
        )

    def stream(self, messages, tools=None):  # noqa: ANN001
        async def generator():
            self.seen.append(list(messages))
            step = self._next()
            for call in step.get("tool_calls", []):
                yield {"type": "tool_calls", "tool_calls": [call]}
            if step.get("text"):
                for word in step["text"].split(" "):
                    yield {"type": "text", "text": word + " "}
            yield {"type": "usage", "prompt_tokens": 8, "completion_tokens": 4}

        return generator()

    async def complete_json(self, messages):  # noqa: ANN001
        self.seen.append(list(messages))
        step = self._next()
        return step.get("json", {})


@pytest.fixture
def fake_provider():
    from app.ai.provider import ToolCall

    def _factory(text: str = "Hello from the chef.", tool_calls: list[dict] | None = None):
        calls = [
            ToolCall(id=entry.get("id", f"call_{index}"), name=entry["name"], arguments=entry.get("arguments", "{}"))
            for index, entry in enumerate(tool_calls or [])
        ]
        return FakeProvider([{"text": text, "tool_calls": calls}])

    return _factory


@pytest_asyncio.fixture
async def demo_credentials(session_factory):
    from app.repositories import users as users_repo

    async with session_factory() as session:
        email = f"demo-{uuid.uuid4().hex[:8]}@example.com"
        user = await users_repo.create_user(
            session, email=email, password_hash=hash_password("chefbro123"), display_name="Demo"
        )
        await session.commit()
        return {"email": email, "password": "chefbro123", "id": str(user.id)}
