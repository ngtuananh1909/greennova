"""OIDC authenticate, callback, and logout endpoints (gated behind OIDC_ENABLED)."""

from fastapi import APIRouter, Depends, Query, Request, status
from fastapi.responses import JSONResponse, RedirectResponse
from redis.asyncio import Redis
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.deps import get_db, get_redis
from app.core.exceptions import HoproAPIException
from app.core.oidc import OIDCService
from app.core.sessions import (
    RedisSessionStore,
    clear_session_cookies,
    set_session_cookies,
)
from app.models.core import User
from app.models.hopro import AuthSource, HoproUserProfile

router = APIRouter(tags=["core-auth"])


def _safe_redirect_target(target: str | None, fallback: str) -> str:
    if target and target.startswith("/") and not target.startswith("//"):
        return target
    return fallback


@router.get("/authenticate/")
async def oidc_authenticate(
    request: Request,
    return_to: str | None = Query(default=None, alias="returnTo"),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    """Initiate Keycloak OIDC Authorization Code + PKCE redirect."""
    oidc = OIDCService(settings)
    callback_url = str(request.url_for("oidc_callback"))
    auth_url, state_payload = oidc.build_authorization_url(callback_url)
    state_payload["return_to"] = _safe_redirect_target(return_to, settings.LOGIN_REDIRECT_URL)

    store = RedisSessionStore(redis, settings)
    await store.create_ephemeral_state(state_payload["state"], state_payload, ttl=600)
    return RedirectResponse(url=auth_url, status_code=status.HTTP_302_FOUND)


@router.get("/callback/", name="oidc_callback")
async def oidc_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: AsyncSession = Depends(get_db),
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse:
    """Handle Keycloak OIDC callback, provision/load User, and issue Redis session."""
    oidc = OIDCService(settings)
    oidc.ensure_enabled()

    if error or not code or not state:
        return RedirectResponse(
            url=settings.LOGIN_REDIRECT_URL_FAILURE,
            status_code=status.HTTP_302_FOUND,
        )

    store = RedisSessionStore(redis, settings)
    saved_state = await store.consume_ephemeral_state(state)
    if saved_state is None:
        raise HoproAPIException(
            code="OIDC_INVALID_STATE",
            message="OIDC state expired or invalid.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    tokens, userinfo = await oidc.exchange_code_and_fetch_userinfo(
        code=code,
        redirect_uri=saved_state["redirect_uri"],
        code_verifier=saved_state.get("code_verifier", ""),
        nonce=saved_state.get("nonce", ""),
    )

    sub = str(userinfo.get("sub") or "").strip()
    if not sub:
        raise HoproAPIException(
            code="OIDC_MISSING_SUB",
            message="OIDC userinfo missing required 'sub' claim.",
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    raw_email = (userinfo.get("email") or "").strip().lower() or None
    stmt = select(User).where(User.sub == sub)
    user = (await db.execute(stmt)).scalar_one_or_none()

    if user is None:
        if not settings.OIDC_CREATE_USER:
            raise HoproAPIException(
                code="USER_NOT_FOUND",
                message="User account does not exist.",
                status_code=status.HTTP_403_FORBIDDEN,
            )
        full_name_parts = [
            str(userinfo[f]).strip()
            for f in settings.OIDC_USERINFO_FULLNAME_FIELDS
            if userinfo.get(f)
        ]
        user = User(
            sub=sub,
            email=raw_email,
            full_name=" ".join(full_name_parts) or userinfo.get("name"),
            short_name=userinfo.get(settings.OIDC_USERINFO_SHORTNAME_FIELD),
            language=settings.LANGUAGE_CODE,
            timezone=settings.TIME_ZONE,
        )
        db.add(user)
        await db.flush()
        db.add(HoproUserProfile(user_id=user.id, auth_source=AuthSource.OIDC.value))
        await db.commit()
    elif not user.is_active:
        raise HoproAPIException(
            code="ACCOUNT_DISABLED",
            message="User account is inactive.",
            status_code=status.HTTP_403_FORBIDDEN,
        )

    session = await store.create_session(
        user_id=str(user.id),
        auth_source=AuthSource.OIDC.value,
        oidc_id_token=tokens.get("id_token"),
    )
    redirect_to = saved_state.get("return_to") or settings.LOGIN_REDIRECT_URL
    response = RedirectResponse(url=redirect_to, status_code=status.HTTP_302_FOUND)
    set_session_cookies(response, session, settings)
    return response


@router.api_route("/logout/", methods=["GET", "POST"], response_model=None)
async def logout(
    request: Request,
    redis: Redis = Depends(get_redis),
    settings: Settings = Depends(get_settings),
) -> RedirectResponse | JSONResponse:
    """Destroy active Redis session and clear cookies (redirecting to OIDC if configured)."""
    session_id = request.cookies.get(settings.SESSION_COOKIE_NAME)
    store = RedisSessionStore(redis, settings)
    session_data = await store.get_session(session_id)
    await store.delete_session(session_id)

    oidc = OIDCService(settings)
    logout_target = oidc.build_logout_url(
        id_token_hint=session_data.oidc_id_token if session_data else None
    )

    if "application/json" in request.headers.get("accept", ""):
        json_resp = JSONResponse({"status": "logged_out", "redirect_url": logout_target})
        clear_session_cookies(json_resp, settings)
        return json_resp

    redirect_resp = RedirectResponse(url=logout_target, status_code=status.HTTP_302_FOUND)
    clear_session_cookies(redirect_resp, settings)
    return redirect_resp
