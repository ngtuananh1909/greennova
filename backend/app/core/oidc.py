"""Optional Keycloak OIDC client powered by Authlib (gated behind OIDC_ENABLED)."""

import base64
import hashlib
import secrets
from typing import Any

import httpx
from authlib.integrations.httpx_client import AsyncOAuth2Client
from authlib.jose import JsonWebToken
from fastapi import status

from app.core.config import Settings, get_settings
from app.core.exceptions import HoproAPIException


def _generate_pkce_pair() -> tuple[str, str]:
    """Return `(code_verifier, code_challenge)` using S256."""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return verifier, challenge


class OIDCService:
    """Keycloak / OpenID Connect authorization code + PKCE helper."""

    def __init__(self, settings: Settings | None = None) -> None:
        self._settings = settings or get_settings()

    def ensure_enabled(self) -> None:
        """Raise 404 when OIDC is disabled."""
        if not self._settings.OIDC_ENABLED:
            raise HoproAPIException(
                code="OIDC_DISABLED",
                message="OIDC authentication is disabled.",
                status_code=status.HTTP_404_NOT_FOUND,
            )
        if (
            not self._settings.OIDC_OP_AUTHORIZATION_ENDPOINT
            or not self._settings.OIDC_OP_TOKEN_ENDPOINT
        ):
            raise HoproAPIException(
                code="OIDC_MISCONFIGURED",
                message="OIDC endpoints are not configured.",
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

    def build_authorization_url(self, redirect_uri: str) -> tuple[str, dict[str, str]]:
        """Build OIDC authorize URL and state metadata for Redis storage."""
        self.ensure_enabled()
        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32) if self._settings.OIDC_USE_NONCE else ""
        code_verifier = ""

        client = AsyncOAuth2Client(
            client_id=self._settings.OIDC_RP_CLIENT_ID,
            client_secret=self._settings.OIDC_RP_CLIENT_SECRET,
            scope=self._settings.OIDC_RP_SCOPES,
            redirect_uri=redirect_uri,
        )
        extra_params: dict[str, Any] = {}
        if nonce:
            extra_params["nonce"] = nonce
        if self._settings.OIDC_USE_PKCE:
            code_verifier, code_challenge = _generate_pkce_pair()
            extra_params["code_challenge"] = code_challenge
            extra_params["code_challenge_method"] = self._settings.OIDC_PKCE_CODE_CHALLENGE_METHOD

        url, _ = client.create_authorization_url(
            self._settings.OIDC_OP_AUTHORIZATION_ENDPOINT,
            state=state,
            **extra_params,
        )
        return url, {
            "state": state,
            "nonce": nonce,
            "code_verifier": code_verifier,
            "redirect_uri": redirect_uri,
        }

    async def exchange_code_and_fetch_userinfo(
        self,
        *,
        code: str,
        redirect_uri: str,
        code_verifier: str = "",
        nonce: str = "",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Exchange authorization code for tokens, verify ID token, and fetch userinfo."""
        self.ensure_enabled()
        async with AsyncOAuth2Client(
            client_id=self._settings.OIDC_RP_CLIENT_ID,
            client_secret=self._settings.OIDC_RP_CLIENT_SECRET,
            redirect_uri=redirect_uri,
            verify=self._settings.OIDC_VERIFY_SSL,
            timeout=self._settings.OIDC_TIMEOUT,
        ) as client:
            token_kwargs: dict[str, Any] = {"code": code}
            if code_verifier:
                token_kwargs["code_verifier"] = code_verifier
            tokens = await client.fetch_token(
                self._settings.OIDC_OP_TOKEN_ENDPOINT,
                **token_kwargs,
            )

            id_token = tokens.get("id_token")
            id_claims: dict[str, Any] = {}
            if id_token and self._settings.OIDC_OP_JWKS_ENDPOINT:
                jwks_resp = await client.get(self._settings.OIDC_OP_JWKS_ENDPOINT)
                jwks_resp.raise_for_status()
                jwt_decoder = JsonWebToken([self._settings.OIDC_RP_SIGN_ALGO])
                claims = jwt_decoder.decode(id_token, jwks_resp.json())
                claims.validate()
                if nonce and claims.get("nonce") != nonce:
                    raise HoproAPIException(
                        code="OIDC_INVALID_NONCE",
                        message="OIDC nonce mismatch.",
                        status_code=status.HTTP_401_UNAUTHORIZED,
                    )
                id_claims = dict(claims)

            userinfo: dict[str, Any] = dict(id_claims)
            if self._settings.OIDC_OP_USER_ENDPOINT:
                headers = {"Authorization": f"Bearer {tokens['access_token']}"}
                async with httpx.AsyncClient(
                    verify=self._settings.OIDC_VERIFY_SSL,
                    timeout=self._settings.OIDC_TIMEOUT,
                ) as http:
                    resp = await http.get(self._settings.OIDC_OP_USER_ENDPOINT, headers=headers)
                    resp.raise_for_status()
                    userinfo.update(resp.json())

        return tokens, userinfo

    def build_logout_url(
        self,
        id_token_hint: str | None = None,
        post_logout_redirect: str | None = None,
    ) -> str:
        """Build OIDC end-session redirect URL or local fallback."""
        if not self._settings.OIDC_ENABLED or not self._settings.OIDC_OP_LOGOUT_ENDPOINT:
            return post_logout_redirect or self._settings.LOGOUT_REDIRECT_URL

        params: list[str] = []
        if id_token_hint:
            params.append(f"id_token_hint={id_token_hint}")
        target = post_logout_redirect or self._settings.LOGOUT_REDIRECT_URL
        if target:
            params.append(f"post_logout_redirect_uri={target}")
        if not params:
            return self._settings.OIDC_OP_LOGOUT_ENDPOINT
        sep = "&" if "?" in self._settings.OIDC_OP_LOGOUT_ENDPOINT else "?"
        return f"{self._settings.OIDC_OP_LOGOUT_ENDPOINT}{sep}{'&'.join(params)}"
