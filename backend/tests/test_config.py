from app.core.config import Settings

def test_openai_key_uses_backend_environment_name(monkeypatch):
    monkeypatch.setenv('OPENAI_API_KEY','example-secret')
    settings=Settings(_env_file=None)
    assert settings.openai_api_key=='example-secret'

def test_gemini_key_uses_backend_environment_name(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY','example-secret')
    settings=Settings(_env_file=None)
    assert settings.gemini_api_key=='example-secret'

def test_groq_key_uses_backend_environment_name(monkeypatch):
    monkeypatch.setenv('GROQ_API_KEY','example-secret')
    settings=Settings(_env_file=None)
    assert settings.groq_api_key=='example-secret'
