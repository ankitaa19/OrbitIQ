import asyncio
from types import SimpleNamespace

from app.services import llm
from app.services.llm import GroqProvider, ProviderError


class FakeRaw:
    status_code = 200
    headers = {
        'x-ratelimit-remaining-requests': '99',
        'x-ratelimit-remaining-tokens': '8000',
        'authorization': 'must-not-be-copied',
    }

    async def parse(self):
        usage = SimpleNamespace(model_dump=lambda: {'prompt_tokens': 12, 'completion_tokens': 4, 'total_tokens': 16})
        choice = SimpleNamespace(message=SimpleNamespace(content='grounded [chunk-1]'), finish_reason='stop')
        return SimpleNamespace(choices=[choice], model='openai/gpt-oss-20b', usage=usage)


class FakeCreate:
    async def create(self, **kwargs):
        assert kwargs['model'] == 'openai/gpt-oss-20b'
        assert kwargs['temperature'] == 0.2
        return FakeRaw()


class FakeErrorCreate:
    def __init__(self, error):
        self.error = error
        self.calls = 0

    async def create(self, **kwargs):
        self.calls += 1
        raise self.error


class FakeRetryCreate:
    def __init__(self):
        self.calls = 0

    async def create(self, **kwargs):
        self.calls += 1
        if self.calls == 1:
            raise FakeHTTPError(503, 'temporarily unavailable')
        return FakeRaw()


class FakeHTTPError(Exception):
    def __init__(self, status_code, message, headers=None):
        self.status_code = status_code
        self.response = SimpleNamespace(headers=headers or {})
        super().__init__(message)


def provider_with(create):
    provider = GroqProvider.__new__(GroqProvider)
    provider.model = 'openai/gpt-oss-20b'
    provider.max_output_tokens = 128
    provider.last_retry_attempts = 0
    provider._semaphore = asyncio.Semaphore(1)
    provider.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(with_raw_response=SimpleNamespace(create=create.create))))
    return provider


def test_groq_provider_returns_actual_model_usage_and_only_quota_headers():
    response = asyncio.run(provider_with(FakeCreate()).generate('test'))
    assert response['provider'] == 'groq'
    assert response['model'] == 'openai/gpt-oss-20b'
    assert response['usage']['total_tokens'] == 16
    assert response['usage']['input_tokens'] == 12 and response['usage']['output_tokens'] == 4
    assert response['quota'] == {'x-ratelimit-remaining-requests': '99', 'x-ratelimit-remaining-tokens': '8000'}
    assert 'authorization' not in response['quota']


def test_groq_auth_and_invalid_model_errors_are_not_retried():
    for status, message, category in ((401, 'bad credential', 'authentication'), (400, 'model not found', 'configuration')):
        create = FakeErrorCreate(FakeHTTPError(status, message))
        try:
            asyncio.run(provider_with(create).generate('test'))
        except ProviderError as error:
            assert error.category == category
            assert create.calls == 1
        else:
            assert False, 'provider failure should not produce an answer'


def test_groq_quota_exhaustion_stops_without_retries(monkeypatch):
    create = FakeErrorCreate(FakeHTTPError(429, 'daily quota exhausted'))
    monkeypatch.setattr(llm.asyncio, 'sleep', lambda *_: None)
    try:
        asyncio.run(provider_with(create).generate('test'))
    except ProviderError as error:
        assert error.category == 'quota_exhausted'
        assert create.calls == 1
        assert error.retry_attempts == 0
    else:
        assert False, 'quota exhaustion must stop generation'


def test_groq_transient_failure_has_bounded_retry_and_records_count(monkeypatch):
    create = FakeRetryCreate()
    async def no_sleep(*_):
        return None
    monkeypatch.setattr(llm.asyncio, 'sleep', no_sleep)
    response = asyncio.run(provider_with(create).generate('test'))
    assert create.calls == 2
    assert response['retry_attempts'] == 1
