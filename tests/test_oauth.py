"""Tests for the experimental OAuth helper (respx-mocked /oidc/token)."""

from __future__ import annotations

from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
import respx

from alfabank.client import AlfaBankClient
from alfabank.exceptions import AlfaBankAPIError
from alfabank.oauth import (
    PRODUCTION_AUTHORIZE_URL,
    PRODUCTION_TOKEN_URL,
    SANDBOX_AUTHORIZE_URL,
    SANDBOX_TOKEN_URL,
    OAuthTokenProvider,
    TokenPair,
    build_authorization_url,
    client_credentials_token,
    exchange_authorization_code,
    refresh_access_token,
)

TOKEN_RESPONSE = {
    "access_token": "t1",
    "token_type": "Bearer",
    "expires_in": 3600,
    "refresh_token": "rt2",
    "scope": "statements",
}


def test_token_url_constants() -> None:
    assert PRODUCTION_TOKEN_URL == "https://baas.alfabank.ru/oidc/token"
    assert SANDBOX_TOKEN_URL == "https://sandbox.alfabank.ru/oidc/token"


def test_authorize_url_constants() -> None:
    assert PRODUCTION_AUTHORIZE_URL == "https://id.alfabank.ru/oidc/authorize"
    assert SANDBOX_AUTHORIZE_URL == "https://id-sandbox.alfabank.ru/oidc/authorize"


def test_build_authorization_url_encodes_all_params() -> None:
    url = build_authorization_url(
        client_id="cid",
        redirect_uri="https://example.com/cb?a=1&b=2",
        scope="statements customer-info",
        state="st ate&x",
    )
    split = urlsplit(url)
    assert f"{split.scheme}://{split.netloc}{split.path}" == PRODUCTION_AUTHORIZE_URL
    form = parse_qs(split.query)
    assert form["response_type"] == ["code"]
    assert form["client_id"] == ["cid"]
    assert form["redirect_uri"] == ["https://example.com/cb?a=1&b=2"]
    assert form["scope"] == ["statements customer-info"]
    assert form["state"] == ["st ate&x"]
    # values must be percent-encoded in the raw query, not spliced in verbatim
    assert "redirect_uri=https%3A%2F%2Fexample.com%2Fcb%3Fa%3D1%26b%3D2" in split.query


def test_build_authorization_url_accepts_sandbox_base() -> None:
    url = build_authorization_url(
        client_id="cid",
        redirect_uri="https://example.com/cb",
        scope="statements",
        state="s",
        authorize_url=SANDBOX_AUTHORIZE_URL,
    )
    assert url.startswith(SANDBOX_AUTHORIZE_URL + "?")


@respx.mock
async def test_exchange_authorization_code_posts_form() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    pair = await exchange_authorization_code(
        client_id="cid",
        client_secret="secret",
        code="auth-code",
        redirect_uri="https://example.com/cb",
    )
    assert isinstance(pair, TokenPair)
    assert pair.access_token == "t1"
    assert pair.refresh_token == "rt2"
    form = parse_qs(route.calls.last.request.content.decode())
    assert form["grant_type"] == ["authorization_code"]
    assert form["code"] == ["auth-code"]
    assert form["redirect_uri"] == ["https://example.com/cb"]
    assert form["client_id"] == ["cid"]
    assert form["client_secret"] == ["secret"]


@respx.mock
async def test_exchange_authorization_code_sends_scope_when_given() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    await exchange_authorization_code(
        client_id="cid",
        client_secret="secret",
        code="auth-code",
        redirect_uri="https://example.com/cb",
        scope="statements",
    )
    form = parse_qs(route.calls.last.request.content.decode())
    assert form["scope"] == ["statements"]


@respx.mock
async def test_exchange_authorization_code_omits_scope_by_default() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    await exchange_authorization_code(
        client_id="cid",
        client_secret="secret",
        code="auth-code",
        redirect_uri="https://example.com/cb",
    )
    form = parse_qs(route.calls.last.request.content.decode())
    assert "scope" not in form


@respx.mock
async def test_refresh_access_token_posts_form() -> None:
    route = respx.post(SANDBOX_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    pair = await refresh_access_token(
        client_id="cid",
        client_secret="secret",
        refresh_token="rt1",
        token_url=SANDBOX_TOKEN_URL,
    )
    assert pair.access_token == "t1"
    form = parse_qs(route.calls.last.request.content.decode())
    assert form["grant_type"] == ["refresh_token"]
    assert form["refresh_token"] == ["rt1"]
    assert "scope" not in form


@respx.mock
async def test_refresh_access_token_sends_scope_when_given() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    await refresh_access_token(
        client_id="cid",
        client_secret="secret",
        refresh_token="rt1",
        scope="statements",
    )
    form = parse_qs(route.calls.last.request.content.decode())
    assert form["grant_type"] == ["refresh_token"]
    assert form["scope"] == ["statements"]


@respx.mock
async def test_client_credentials_token_posts_form() -> None:
    route = respx.post(SANDBOX_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    pair = await client_credentials_token(
        client_id="cid",
        client_secret="secret",
        scope="sbp",
        token_url=SANDBOX_TOKEN_URL,
    )
    assert pair.access_token == "t1"
    form = parse_qs(route.calls.last.request.content.decode())
    assert form["grant_type"] == ["client_credentials"]
    assert form["client_id"] == ["cid"]
    assert form["client_secret"] == ["secret"]
    assert form["scope"] == ["sbp"]


@respx.mock
async def test_client_credentials_token_omits_scope_by_default() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    await client_credentials_token(client_id="cid", client_secret="secret")
    form = parse_qs(route.calls.last.request.content.decode())
    assert form["grant_type"] == ["client_credentials"]
    assert "scope" not in form


@respx.mock
async def test_token_endpoint_error_is_mapped() -> None:
    respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(
            400, json={"error": "invalid_grant", "error_description": "code expired"}
        )
    )
    with pytest.raises(AlfaBankAPIError) as exc_info:
        await refresh_access_token(client_id="c", client_secret="s", refresh_token="rt")
    assert exc_info.value.error_code == "invalid_grant"


@respx.mock
async def test_provider_caches_until_expiry() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        return_value=httpx.Response(200, json=TOKEN_RESPONSE)
    )
    provider = OAuthTokenProvider(
        client_id="cid", client_secret="secret", refresh_token="rt1"
    )
    assert await provider() == "Bearer t1"
    assert await provider() == "Bearer t1"
    assert route.call_count == 1  # second call served from cache


@respx.mock
async def test_provider_refreshes_expired_token_and_rotates_refresh_token() -> None:
    route = respx.post(PRODUCTION_TOKEN_URL).mock(
        side_effect=[
            httpx.Response(
                200,
                json={"access_token": "t1", "expires_in": 1, "refresh_token": "rt2"},
            ),
            httpx.Response(
                200,
                json={"access_token": "t2", "expires_in": 3600, "refresh_token": "rt3"},
            ),
        ]
    )
    # leeway larger than expires_in -> token is treated as expired immediately
    provider = OAuthTokenProvider(
        client_id="cid", client_secret="secret", refresh_token="rt1", leeway=10.0
    )
    assert await provider() == "Bearer t1"
    assert await provider() == "Bearer t2"
    assert route.call_count == 2
    # the second request must use the rotated refresh token from the first response
    second_form = parse_qs(route.calls[1].request.content.decode())
    assert second_form["refresh_token"] == ["rt2"]


@respx.mock
async def test_provider_exposes_current_refresh_token() -> None:
    respx.post(PRODUCTION_TOKEN_URL).mock(
        side_effect=[
            httpx.Response(
                200,
                json={"access_token": "t1", "expires_in": 1, "refresh_token": "rt2"},
            ),
            httpx.Response(
                200,
                json={"access_token": "t2", "expires_in": 3600, "refresh_token": "rt3"},
            ),
        ]
    )
    provider = OAuthTokenProvider(
        client_id="cid", client_secret="secret", refresh_token="rt1", leeway=10.0
    )
    assert provider.refresh_token == "rt1"
    await provider()
    assert provider.refresh_token == "rt2"  # rotated by the first refresh
    await provider()
    assert provider.refresh_token == "rt3"


async def test_provider_plugs_into_client(mock_api: respx.MockRouter) -> None:
    mock_api.post("/oidc/token").mock(return_value=httpx.Response(200, json=TOKEN_RESPONSE))
    api_route = mock_api.get("/api/v2/customer-info").mock(
        return_value=httpx.Response(200, json={})
    )
    provider = OAuthTokenProvider(
        client_id="cid", client_secret="secret", refresh_token="rt1"
    )
    async with AlfaBankClient(token_provider=provider, max_retries=0) as client:
        await client.customer.info()
    assert api_route.calls.last.request.headers["Authorization"] == "Bearer t1"
