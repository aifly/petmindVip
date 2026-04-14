"""
PetGuard AI - Clerk JWT 认证中间件

验证从前端传来的 Clerk JWT token，提取 userId。
"""

import jwt
import logging
from datetime import datetime
from typing import Any

import httpx
import config

logger = logging.getLogger("petguard.auth")

# Cache Clerk's public keys (PEM format), refreshed periodically
_jwks_cache: dict[str, str] = {}
_jwks_cache_time: float = 0
JWKS_CACHE_TTL = 3600  # 1 hour


async def get_clerk_public_key(token: str) -> str:
    """Get the public key for verifying a Clerk JWT token."""
    global _jwks_cache, _jwks_cache_time

    now = datetime.now().timestamp()

    # Return cached key if still valid
    if _jwks_cache and (now - _jwks_cache_time) < JWKS_CACHE_TTL:
        # Extract kid from token header
        try:
            header = jwt.get_unverified_header(token)
            kid = header.get("kid", "")
            if kid in _jwks_cache:
                return _jwks_cache[kid]
        except Exception:
            pass

    # Fetch JWKS from Clerk
    try:
        import urllib.parse
        decoded = jwt.decode(token, options={"verify_signature": False})
        issuer = decoded.get("iss", "")
        if not issuer:
            raise ValueError("Cannot determine token issuer")

        jwks_url = f"{issuer}/.well-known/jwks.json"

        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.get(jwks_url)
            resp.raise_for_status()
            jwks_data = resp.json()

        # Convert JWK to PEM and cache
        from cryptography.hazmat.primitives.asymmetric import rsa
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.backends import default_backend
        import base64

        _jwks_cache.clear()
        for key_data in jwks_data.get("keys", []):
            kid = key_data.get("kid", "")
            # Build PEM from JWK components
            n = int.from_bytes(base64.urlsafe_b64decode(key_data["n"] + "=="), "big")
            e = int.from_bytes(base64.urlsafe_b64decode(key_data["e"] + "=="), "big")
            public_key = rsa.RSAPublicNumbers(e, n).public_key(default_backend())
            pem = public_key.public_bytes(
                encoding=serialization.Encoding.PEM,
                format=serialization.PublicFormat.SubjectPublicKeyInfo,
            ).decode()
            _jwks_cache[kid] = pem

        _jwks_cache_time = now

        # Get the key for this token
        header = jwt.get_unverified_header(token)
        kid = header.get("kid", "")
        if kid in _jwks_cache:
            return _jwks_cache[kid]

        raise ValueError(f"Key ID {kid} not found in JWKS")

    except Exception as e:
        logger.error(f"Failed to fetch Clerk JWKS: {e}")
        raise ValueError(f"Authentication service unavailable: {e}") from e


async def verify_clerk_token(token: str) -> dict[str, Any]:
    """
    Verify a Clerk JWT token and return the payload.

    Args:
        token: The JWT token string (without "Bearer " prefix).

    Returns:
        dict: The decoded token payload containing 'sub' (user ID), 'exp', etc.

    Raises:
        ValueError: If token is invalid or expired.
    """
    if not token:
        raise ValueError("Missing authentication token")

    if not config.CLERK_SECRET_KEY:
        logger.warning("CLERK_SECRET_KEY not configured, auth disabled")
        # In dev mode, allow without verification
        return {"sub": "dev-user", "exp": 9999999999}

    try:
        public_key = await get_clerk_public_key(token)

        payload = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            options={
                "verify_aud": False,  # Clerk doesn't use aud for user tokens
            },
        )

        return payload

    except jwt.ExpiredSignatureError:
        raise ValueError("Token has expired") from None
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid token: {e}")
        raise ValueError("Invalid authentication token") from e
    except Exception as e:
        logger.error(f"Token verification failed: {e}")
        raise ValueError(f"Authentication failed: {e}") from e
