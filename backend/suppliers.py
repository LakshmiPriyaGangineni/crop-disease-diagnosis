"""Neon Auth identities and owner-scoped fertilizer shop listings."""
import os
import re
import unicodedata
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import jwt
from flask import Blueprint, jsonify, request

suppliers = Blueprint("suppliers", __name__)
FIELDS = {"store": (2, 100), "address": (3, 200), "city": (2, 80),
          "state": (2, 80), "phone": (10, 10), "pin": (6, 6)}
COLUMNS = ", ".join(FIELDS)

# Public browser endpoint for the CropCure project. No database credentials.
LOCAL_AUTH_URL = "https://ep-tiny-water-brh8u2o1.neonauth.c-6.ap-southeast-1.aws.neon.tech/neondb/auth"
LOCAL_JWKS_URL = LOCAL_AUTH_URL + "/.well-known/jwks.json"


class Unavailable(Exception):
    pass


def query(statement, *params):
    """Neon SQL over HTTPS. Parameters are sent separately from the SQL text."""
    url = os.getenv("DATABASE_URL", "")
    host = urlsplit(url).hostname
    if not host or not host.endswith(".neon.tech"):
        raise Unavailable()
    try:
        result = httpx.post(
            f"https://{host}/sql", headers={"Neon-Connection-String": url},
            json={"query": statement, "params": params}, timeout=15,
        )
        result.raise_for_status()
        return result.json()["rows"]
    except (httpx.HTTPError, KeyError, ValueError) as exc:
        raise Unavailable() from exc


@suppliers.cli.command("init")
def init_database():
    """Create the application table on a branch with Neon Auth enabled."""
    query(Path(__file__).with_name("schema.sql").read_text())
    print("Supplier table ready.")


@suppliers.errorhandler(Unavailable)
def unavailable(_exc):
    return jsonify(error="unavailable"), 503


def matches_cropcure_database(database_url):
    """Recognize the direct and pooled connections for this exact Neon branch."""
    auth = urlsplit(LOCAL_AUTH_URL)
    hosts = {auth.hostname.replace(".neonauth.", suffix) for suffix in (".", "-pooler.")}
    try:
        database = urlsplit(database_url)
        return (database.scheme in {"postgres", "postgresql"}
                and database.hostname in hosts
                and database.path == auth.path.removesuffix("/auth"))
    except ValueError:
        return False


def configure_quick_start(env_file):
    """Use CropCure's public login in the local launcher for an unconfigured ZIP."""
    if env_file.exists():
        return
    # Never pair the bundled issuer with a database inherited from another app.
    database = os.getenv("DATABASE_URL")
    if database and not matches_cropcure_database(database):
        del os.environ["DATABASE_URL"]
        print("Ignoring an unrelated database for this session. Configure .env to use your own project.")
    os.environ["NEON_AUTH_BASE_URL"] = LOCAL_AUTH_URL
    os.environ["NEON_AUTH_JWKS_URL"] = LOCAL_JWKS_URL
    print("Using CropCure's public Neon Auth service for this local session.")


def auth_base_url():
    configured = os.getenv("NEON_AUTH_BASE_URL", "").strip().rstrip("/")
    if configured:
        try:
            url = urlsplit(configured)
            if (url.scheme == "https" and url.hostname and not url.username
                    and not url.password and not url.query and not url.fragment):
                return configured
        except ValueError:
            pass
        return ""
    # An unrelated database or signing-key provider needs its own explicit issuer.
    database = os.getenv("DATABASE_URL", "").strip()
    jwks = os.getenv("NEON_AUTH_JWKS_URL", "").strip()
    if ((not database or matches_cropcure_database(database))
            and jwks in {"", LOCAL_JWKS_URL}
            and request.remote_addr in {"127.0.0.1", "::1"}
            and urlsplit("//" + request.host).hostname in {"localhost", "127.0.0.1", "::1"}):
        return LOCAL_AUTH_URL
    return ""


@suppliers.get("/api/auth/config")
def auth_config():
    response = jsonify(url=auth_base_url())
    response.headers["Cache-Control"] = "no-store"
    return response


@lru_cache(maxsize=2)
def signing_keys(url):
    return jwt.PyJWKClient(url, timeout=8)


def owner_id():
    auth = request.authorization
    if not auth or auth.type != "bearer" or not auth.token:
        return None
    base = auth_base_url()
    if not base:
        raise Unavailable()
    issuer = "https://" + urlsplit(base).netloc
    url = os.getenv("NEON_AUTH_JWKS_URL", "").strip() or base + "/.well-known/jwks.json"
    try:
        key = signing_keys(url).get_signing_key_from_jwt(auth.token)
        claims = jwt.decode(auth.token, key.key, algorithms=["EdDSA"],
                            audience=issuer, issuer=issuer,
                            options={"require": ["exp", "sub", "iat"]})
        if claims.get("banned"):
            return None
        return str(UUID(claims["sub"]))
    except jwt.PyJWKClientConnectionError as exc:
        raise Unavailable() from exc
    except (jwt.PyJWTError, ValueError, TypeError):
        return None


def validate(data):
    if not isinstance(data, dict) or not isinstance(data.get("published"), bool):
        return None
    fields = {}
    for name, (minimum, maximum) in FIELDS.items():
        raw = data.get(name)
        if not isinstance(raw, str):
            return None
        value = unicodedata.normalize("NFC", raw.strip())
        if not minimum <= len(value) <= maximum or not value.replace("\u200d", "").replace("\u200c", "").isprintable():
            return None
        fields[name] = value
    if not re.fullmatch(r"[6-9][0-9]{9}", fields["phone"]):
        return None
    if not re.fullmatch(r"[1-9][0-9]{5}", fields["pin"]):
        return None
    return fields


@suppliers.route("/api/suppliers/me", methods=["GET", "PUT"])
def my_shop():
    owner = owner_id()
    if not owner:
        return jsonify(error="unauthorized"), 401
    if request.method == "GET":
        rows = query(f"SELECT {COLUMNS}, published FROM public.fertilizer_shops WHERE owner_id=$1", owner)
    else:
        data = request.get_json(silent=True)
        fields = validate(data)
        if not fields:
            return jsonify(error="invalid"), 400
        rows = query(f"""
            INSERT INTO public.fertilizer_shops (owner_id, {COLUMNS}, published)
            VALUES ($1, $2, $3, $4, $5, $6, $7, $8)
            ON CONFLICT (owner_id) DO UPDATE SET
                store=excluded.store, address=excluded.address, city=excluded.city,
                state=excluded.state, phone=excluded.phone, pin=excluded.pin,
                published=excluded.published, updated_at=now()
            RETURNING {COLUMNS}, published
        """, owner, *fields.values(), data["published"])
    response = jsonify(shop=rows[0] if rows else None)
    response.headers["Cache-Control"] = "no-store"
    return response


@suppliers.get("/api/suppliers")
def directory():
    location = unicodedata.normalize("NFC", request.args.get("location", "").strip())
    if not 2 <= len(location) <= 100:
        return jsonify(error="invalid"), 400
    rows = query(f"""
        SELECT {COLUMNS} FROM public.fertilizer_shops
        WHERE published AND (pin=$1 OR lower(city)=lower($1) OR lower(state)=lower($1))
        ORDER BY updated_at DESC LIMIT 50
    """, location)
    response = jsonify(shops=rows)
    response.headers["Cache-Control"] = "no-store"
    return response
