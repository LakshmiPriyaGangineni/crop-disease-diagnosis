"""Run with python -m pytest backend/test_features.py. No external accounts needed."""
import io
import json
import time
import wave
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from backend.app import app
from backend.speech import VOICES
from backend import suppliers
from rag.languages import FRONTEND, LANGUAGES
from rag import llm_service


@pytest.fixture
def client():
    return app.test_client()


@pytest.fixture
def auth(monkeypatch):
    issuer = "https://test.neonauth.neon.tech"
    monkeypatch.setenv("NEON_AUTH_BASE_URL", issuer + "/neondb/auth")
    key = Ed25519PrivateKey.generate()
    keys = SimpleNamespace(get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key()))
    monkeypatch.setattr(suppliers, "signing_keys", lambda url: keys)

    def issue(owner, **changes):
        claims = dict(iss=issuer, aud=issuer, sub=owner, iat=int(time.time()), exp=int(time.time()) + 60)
        claims.update(changes)
        return {"Authorization": "Bearer " + jwt.encode(claims, key, algorithm="EdDSA")}
    return issue


def test_auth_required_and_invalid_tokens(client, auth):
    owner = str(uuid4())
    for headers in [{}, auth(owner, exp=0), auth(owner, iss="other"),
                    auth(owner, aud="other"), auth(owner, banned=True), auth("bogus")]:
        assert client.get("/api/suppliers/me", headers=headers).status_code == 401
        assert client.put("/api/suppliers/me", headers=headers, json={}).status_code == 401


SHOP = dict(store="कृषि स्टोर", phone="9000000000", address="Main Road",
            city="पुणे", state="महाराष्ट्र", pin="411001", published=False)


def test_owner_scoped_edit_and_private_search(client, auth, monkeypatch):
    records = {}

    def query(sql, *params):
        if "INSERT" in sql:
            assert "ON CONFLICT (owner_id)" in sql
            records[params[0]] = dict(zip([*suppliers.FIELDS, "published"], params[1:]))
        if "WHERE published" in sql:
            assert "owner_id" not in sql
            return [row for row in records.values() if row["published"] and row["city"] == params[0]]
        assert "owner_id" in sql
        return [records[params[0]]] if params[0] in records else []

    monkeypatch.setattr(suppliers, "query", query)
    first, second = str(uuid4()), str(uuid4())
    url = "/api/suppliers/me"
    other = "/api/suppliers?location=पुणे"
    assert client.put(url, headers=auth(first), json={**SHOP, "owner_id": second}).json["shop"] == SHOP
    assert client.get(url, headers=auth(second)).json["shop"] is None
    assert client.get(other).json["shops"] == []
    published = {**SHOP, "published": True}
    assert client.put(url, headers=auth(first), json=published).json["shop"] == published
    assert client.get(other).json["shops"] == [published]
    assert len(records) == 1
    assert client.get(url, headers=auth(first)).headers["Cache-Control"] == "no-store"


@pytest.mark.parametrize("field,value", [("phone", "123"), ("phone", "1000000000"),
                                         ("store", " "), ("published", "false"),
                                         ("city", 10), ("pin", "000000")])
def test_invalid_shop(client, auth, field, value):
    response = client.put("/api/suppliers/me", headers=auth(str(uuid4())), json={**SHOP, field: value})
    assert response.status_code == 400


def test_public_config_and_directory(client, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://user:secret@invalid")
    assert set(client.get("/api/auth/config").json) == {"url"}
    assert client.get("/api/suppliers?location=411001").status_code == 503
    assert client.get("/api/suppliers?location=").status_code == 400
    assert client.get("/shops/search?location=पुणे").json["location"] == "पुणे"


def test_signin_script_shipped_on_every_page(client):
    for page in FRONTEND.glob("*.html"):
        assert 'src="account.bundle.js"' in page.read_text(encoding="utf-8")
    response = client.get("/account.bundle.js")
    assert response.status_code == 200
    assert b"/api/auth/config" in response.data


def test_auth_local_defaults_and_overrides(client, monkeypatch):
    for key in ("NEON_AUTH_BASE_URL", "NEON_AUTH_JWKS_URL", "DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)
    route = "/api/auth/config"
    for host in ("localhost", "127.0.0.1"):
        response = client.get(route, base_url=f"http://{host}:5000")
        assert response.json == {"url": suppliers.LOCAL_AUTH_URL}
        assert response.headers["Cache-Control"] == "no-store"
    assert client.get(route, base_url="https://other.example").json == {"url": ""}
    assert client.get(route, environ_overrides={"REMOTE_ADDR": "192.0.2.11"}).json == {"url": ""}
    monkeypatch.setenv("DATABASE_URL", "postgresql://other.example/db")
    assert client.get(route).json == {"url": ""}
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "https://other.example/db/auth/")
    assert client.get(route).json == {"url": "https://other.example/db/auth"}
    monkeypatch.setenv("NEON_AUTH_BASE_URL", "postgresql://user:secret@other.example/db")
    assert client.get(route).json == {"url": ""}


@pytest.mark.parametrize("pooler", ["", "-pooler"])
def test_local_login_with_matching_database(client, monkeypatch, pooler):
    monkeypatch.delenv("NEON_AUTH_BASE_URL", raising=False)
    monkeypatch.setenv("NEON_AUTH_JWKS_URL", suppliers.LOCAL_JWKS_URL)
    endpoint = suppliers.LOCAL_AUTH_URL.replace(".neonauth.", pooler + ".")
    database = endpoint.replace("https://", "postgresql://user:password@").removesuffix("/auth")
    monkeypatch.setenv("DATABASE_URL", database + "?sslmode=require")
    assert client.get("/api/auth/config").json == {"url": suppliers.LOCAL_AUTH_URL}
    monkeypatch.setenv("DATABASE_URL", database + "_other")
    assert client.get("/api/auth/config").json == {"url": ""}
    monkeypatch.setenv("DATABASE_URL", database)
    monkeypatch.setenv("NEON_AUTH_JWKS_URL", "https://other.example/jwks")
    assert client.get("/api/auth/config").json == {"url": ""}


@pytest.mark.parametrize("has_env", [False, True])
def test_windows_launcher_isolates_fresh_zip_only(client, monkeypatch, tmp_path, has_env):
    import os

    custom = "https://other.example/db/auth"
    database = "postgresql://other.example/db"
    monkeypatch.setenv("NEON_AUTH_BASE_URL", custom if has_env else "")
    monkeypatch.setenv("NEON_AUTH_JWKS_URL", custom + "/.well-known/jwks.json")
    monkeypatch.setenv("DATABASE_URL", database)
    env = tmp_path / ".env"
    if has_env:
        env.write_text("NEON_AUTH_BASE_URL=" + custom)
    suppliers.configure_quick_start(env)
    expected = custom if has_env else suppliers.LOCAL_AUTH_URL
    assert client.get("/api/auth/config").json == {"url": expected}
    assert os.getenv("NEON_AUTH_JWKS_URL") == expected + "/.well-known/jwks.json"
    assert os.getenv("DATABASE_URL") == (database if has_env else None)
    assert env.exists() == has_env


def test_language_catalog(client):
    choices = client.get("/languages").json["languages"]
    assert len(choices) == len(LANGUAGES) == 23
    assert set(LANGUAGES) == set("en as bn brx doi gu hi kn ks kok mai ml mni mr ne or pa sa sat sd ta te ur".split())
    english = json.loads((FRONTEND / "locales/en.json").read_text(encoding="utf-8"))
    for code in LANGUAGES:
        locale = client.get(f"/locales/{code}.json").json
        for section, strings in english.items():
            assert set(strings) == set(locale[section]), (code, section)
            assert all(value.strip() for value in locale[section].values())


@pytest.mark.parametrize("code", LANGUAGES)
def test_language_reaches_chat_and_diagnosis(client, code, monkeypatch):
    monkeypatch.setenv("INDICTRANS_MODEL_DIR", "")
    item = LANGUAGES[code]
    question = dict(message="Symptoms?", language=code + "-IN")
    with patch.object(llm_service, "get_api_key", return_value="dummy"), \
         patch.object(llm_service, "call_groq", return_value="Answer") as call, \
         patch.object(llm_service, "retrieve", return_value=llm_service.knowledge_records()[:3]):
        for context in [{}, dict(predicted_class="Apple_Rust", confidence=.3,
                                 top3=[{"class": "Apple_Rust", "probability": .3}])]:
            result = client.post("/chat", json={**question, **context})
            assert result.status_code == 200
            prompt = call.call_args.args[0][0]["content"]
            assert item["name"] in prompt and item["native_name"] in prompt
            if context:
                assert result.json["uncertain"]
                assert "UNCERTAIN" in prompt


@pytest.mark.parametrize("code", sorted(VOICES))
def test_speech_audio(client, code):
    phrase = client.get(f"/locales/{code}.json").json["voice"]["speak"]
    result = client.post("/api/speech", json={"language": code, "text": phrase})
    assert result.mimetype == "audio/wav"
    with wave.open(io.BytesIO(result.data)) as audio:
        assert audio.getnframes() > 1000
        assert audio.getnchannels() == 1


def test_voice_errors(client):
    assert client.post("/api/speech", json={"language": "xx", "text": "x"}).status_code == 422
    assert client.post("/api/speech", json={"language": "hi", "text": "x" * 2001}).status_code == 400


def test_optional_translation_reaches_reply(client, monkeypatch):
    monkeypatch.setenv("INDICTRANS_MODEL_DIR", "/models/example")
    with patch.object(llm_service, "get_api_key", return_value="dummy"), \
         patch.object(llm_service, "call_groq", return_value="A short answer."), \
         patch.object(llm_service, "translate_answer", return_value="छोटा जवाब।") as translate:
        response = client.post("/chat", json={"message": "Symptoms?", "language": "hi"})
        assert response.json["answer"] == "छोटा जवाब।"
        translate.assert_called_once_with("A short answer.", "hi", "/models/example")


def test_page_labels_match_catalog():
    import re
    english = json.loads((FRONTEND / "locales/en.json").read_text(encoding="utf-8"))
    for page in [*FRONTEND.glob("*.html"), FRONTEND.parent / "client/account.js"]:
        html = page.read_text(encoding="utf-8")
        for section, key in re.findall(r'data-i18n(?:-label|-placeholder)?="(\w+)\.(\w+)"', html):
            assert key in english[section], (page.name, section, key)
