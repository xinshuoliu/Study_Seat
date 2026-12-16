"""Verify Supabase Auth sign-in tokens. Supabase signs them with an asymmetric key, so the API only needs the
project URL (SUPABASE_URL) to fetch the public keys; there is no shared secret to store."""

import os

import jwt
from fastapi import Header, HTTPException

_jwks_client: jwt.PyJWKClient | None = None


def supabase_url() -> str:
    return os.getenv("SUPABASE_URL", "").rstrip("/")


def signing_key(token: str):
    """The public key that signed this token. PyJWKClient caches the key set. Tests replace this function."""
    global _jwks_client
    if _jwks_client is None:
        _jwks_client = jwt.PyJWKClient(f"{supabase_url()}/auth/v1/.well-known/jwks.json")
    return _jwks_client.get_signing_key_from_jwt(token).key


def current_user_id(authorization: str | None = Header(default=None)) -> str:
    if not supabase_url():
        raise HTTPException(503, "Sign-in is not configured on the server")
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(401, "Sign in required")
    try:
        claims = jwt.decode(
            token,
            signing_key(token),
            algorithms=["ES256", "RS256"],
            audience="authenticated",
            issuer=f"{supabase_url()}/auth/v1",
            options={"require": ["exp", "sub"]},
        )
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired sign-in")
    return claims["sub"]
