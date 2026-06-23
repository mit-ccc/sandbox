"""Utility functions for logging in/out via Cortico and retrieving user data."""

import json
import time
from typing import Any, cast

import requests

from app.errors import (
    AuthenticationError,
    CorticoAPIError,
    NetworkError,
    SessionExpiredError,
)
from app.utils.common import get_aws_secret, get_default_logger
from app.utils.cortico.token_storage import CorticoTokenStorage
from app.utils.rate_limiter import CorticoRateLimiter

# Cortico API endpoints
CORTICO_ACCOUNTS_API_BASE_URL = "https://accounts.cortico.ai/api"
CORTICO_API_V1_BASE_URL = "https://api.cortico.ai/v1"
CORTICO_API_V2_BASE_URL = "https://api2.cortico.ai/v2"
ENDPOINTS = {
    "collections": "/collections",
    "conversations": "/conversations",
    "login": "/login",
    "logout": "/logout",
    "me": "/me",
    "refresh": "/refresh-token",
    "roles": "/roles",
    "snippets": "/snippets",
}

CORTICO_API_KEY_SECRET_NAME = "cortico_machine_user_prod_api_key"
REQUEST_TIMEOUT = 30  # in seconds

# Default logger
logger = get_default_logger(__name__)


def _cortico_request_with_refresh(
    access_token: str,
    refresh_token: str,
    token_storage: CorticoTokenStorage,
    url: str,
    user_id: int,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    rate_limiter: CorticoRateLimiter | None = None,
) -> requests.Response:
    """
    Make a request to the Cortico API with automatic token refresh.

    Args:
        access_token: The access token to use for the request
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        url: The URL to make the request to
        user_id: The ID of the user
        method: HTTP method
        params: URL parameters
        rate_limiter: Optional rate limiter instance

    Returns:
        Response object

    Raises:
        SessionExpiredError: If token refresh fails
        NetworkError: If network request fails
        CorticoAPIError: For other API errors
    """
    # Fetch fresh tokens from Redis
    fresh_tokens = token_storage.get_tokens(user_id)
    if fresh_tokens:
        access_token = fresh_tokens["accessToken"]
        refresh_token = fresh_tokens["refreshToken"]
        logger.debug(f"Using fresh tokens for user {user_id}")
    else:
        logger.warning(
            f"No tokens found in storage for user {user_id}, using provided tokens"
        )

    scope = str(user_id)
    response = _make_request(
        url=url,
        access_token=access_token,
        method=method,
        params=params,
        rate_limiter=rate_limiter,
        scope=scope,
    )

    # Get new tokens if authentication fails
    if response.status_code == 401:
        logger.info(f"Authentication failed, refreshing tokens: {response.json()}")
        try:
            response_data = response.json()
            # Check if token is actually expired
            is_token_expired = (
                response_data.get("code") == 401
                and response_data.get("status") == "Unauthorized"
            )
            if is_token_expired:
                logger.info("Token expired, attempting refresh")
                new_access_token = _refresh_tokens_with_lock(
                    refresh_token, token_storage, user_id, rate_limiter=rate_limiter
                )
                response = _make_request(
                    url,
                    access_token=new_access_token,
                    method=method,
                    params=params,
                    rate_limiter=rate_limiter,
                    scope=scope,
                )
            else:
                msg = f"Non-token 401 error: {response_data}"
                logger.warning(msg)
                raise AuthenticationError(f"Authentication failed: {response_data}")
        except SessionExpiredError:
            logger.error("Session expired, user needs to log in again")
            raise
        except json.JSONDecodeError as e:
            logger.warning(f"Could not parse 401 response as JSON: {e}")
            raise SessionExpiredError(
                f"Invalid response during token refresh: "
                f"{response.content.decode('utf-8')}. \n{e}"
            ) from e
        except (NetworkError, CorticoAPIError):
            logger.error("Failed to refresh tokens due to network/API error")
            raise SessionExpiredError(
                "Unable to refresh tokens, please log in again"
            ) from None
        except Exception as e:
            logger.error(f"Token refresh failed: {str(e)}")
            raise SessionExpiredError("Refreshing tokens failed, logging out") from e

    response.raise_for_status()
    return response


def _get_auth_headers(access_token: str) -> dict[str, str]:
    """
    Get authorization header for Cortico API requests.

    Args:
        access_token: The access token to use for the request

    Returns:
        Dictionary with Authorization header
    """
    return {"Authorization": f"Bearer {access_token}"}


def _make_request(
    url: str,
    access_token: str | None = None,
    data: dict[str, Any] | None = None,
    max_retries: int = 5,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    rate_limiter: CorticoRateLimiter | None = None,
    scope: str = "global",
) -> requests.Response:
    """Make an HTTP request with rate limiting and exponential backoff.

    Args:
        url: The URL to make the request to
        access_token: The access token to use for the request
        data: Request body data for POST requests
        max_retries: Maximum number of retries
        method: HTTP method
        params: URL parameters (always sent as query string)
        rate_limiter: Optional rate limiter instance
        scope: Rate limit scope key (e.g. user ID). Defaults to "global".

    Returns:
        Response object

    Raises:
        NetworkError: If network request fails after max retries
        CorticoAPIError: For non-recoverable HTTP errors
    """
    for attempt in range(max_retries):
        if rate_limiter is not None:
            # Wait until rate limiter allows a request
            rate_limiter.acquire(wait=True, scope=scope)

        user_headers = _get_auth_headers(access_token) if access_token else {}
        try:
            if method.upper() == "GET":
                response = requests.get(
                    url=url,
                    headers=user_headers,
                    params=params,
                    timeout=REQUEST_TIMEOUT,
                )
            elif method.upper() == "POST":
                response = requests.post(
                    url=url,
                    json=data,
                    headers=user_headers,
                    params=params,
                    timeout=REQUEST_TIMEOUT,
                )
            else:
                raise ValueError(f"Unsupported HTTP method: {method}")

            # Update rate limits from response headers for monitoring
            if rate_limiter is not None:
                rate_limiter.update_limits_from_headers(dict(response.headers))

            # Check for rate limit response
            if response.status_code == 429:
                if attempt == max_retries - 1:
                    raise CorticoAPIError(
                        f"Rate limit exceeded after {max_retries} retries"
                    )

                if rate_limiter is not None:
                    # Wait for the cooldown period
                    retry_after = response.headers.get("Retry-After")
                    cooldown_seconds = float(retry_after) if retry_after else 30
                    rate_limiter.set_cooldown(cooldown_seconds, scope=scope)
                    rate_limiter.acquire(wait=True, scope=scope)
                continue

            return response

        except requests.exceptions.Timeout as e:
            if attempt == max_retries - 1:
                raise NetworkError(
                    f"Request timed out after {max_retries} retries"
                ) from e
            continue

        except requests.exceptions.ConnectionError as e:
            if attempt == max_retries - 1:
                raise NetworkError(
                    f"Connection failed after {max_retries} retries"
                ) from e
            continue

        except requests.exceptions.RequestException as e:
            # Don't retry on non-recoverable errors
            has_rate_limit = (
                hasattr(e, "response")
                and e.response is not None
                and e.response.status_code == 429
            )
            if not has_rate_limit:
                raise NetworkError(f"Network error: {str(e)}") from e

            # Don't retry if max attempts reached
            if attempt == max_retries - 1:
                raise CorticoAPIError(
                    f"Rate limit exceeded after {max_retries} retries"
                ) from e

            # Wait until rate limiter allows a request
            if rate_limiter is not None:
                retry_after = response.headers.get("Retry-After")
                cooldown_seconds = float(retry_after) if retry_after else 60
                rate_limiter.set_cooldown(cooldown_seconds, scope=scope)
                rate_limiter.acquire(wait=True, scope=scope)
            continue

    # If we get here, we've exhausted all retries
    raise NetworkError(f"Request failed after {max_retries} retries")


def _make_request_with_api_key(
    url: str,
    api_key: str,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    rate_limiter: CorticoRateLimiter | None = None,
) -> requests.Response:
    """
    Make a request to the Cortico API with an API key.

    Args:
        url: The URL to make the request to
        api_key: The API key to use for the request
        method: HTTP method
        params: URL parameters
        rate_limiter: Optional rate limiter instance

    Returns:
        Response object
    """
    try:
        response = _make_request(
            url=url,
            access_token=api_key,
            method=method,
            params=params,
            rate_limiter=rate_limiter,
        )
        response.raise_for_status()
        return response
    except Exception:
        logger.error("Error making request", exc_info=True)
        raise


def _paginate_cortico_v1_request(
    url: str,
    access_token: str = "",
    api_key: str | None = None,
    refresh_token: str = "",
    token_storage: CorticoTokenStorage | None = None,
    user_id: int = 0,
    method: str = "GET",
    params: dict[str, Any] | None = None,
    rate_limiter: CorticoRateLimiter | None = None,
) -> list[dict[str, Any]]:
    """
    Paginate a Cortico v1 API request.

    Args:
        url: The URL to make the request to
        access_token: The access token to use for the request
        api_key: Optional API key; when provided, bypasses user token auth
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        user_id: The ID of the user
        method: HTTP method
        params: URL parameters
        rate_limiter: Optional rate limiter instance

    Returns:
        List of all paginated data
    """
    # Get first page
    if api_key is not None:
        response = _make_request_with_api_key(
            url, api_key, method, params, rate_limiter
        )
    else:
        assert token_storage is not None, (
            "token_storage required when api_key is not set"
        )
        response = _cortico_request_with_refresh(
            access_token,
            refresh_token,
            token_storage,
            url,
            user_id,
            method,
            params,
            rate_limiter,
        )

    # Get total pages from response headers
    page_dict_string = response.headers.get("x-pagination", """{"total_pages": 1}""")
    page_dict = json.loads(page_dict_string)
    total_pages = page_dict["total_pages"]

    try:
        all_data = response.json()
        if isinstance(all_data, dict):
            all_data = [all_data]
    except Exception:
        logger.warning(f"Failed to parse JSON response from {url}")
        all_data = []

    if total_pages <= 1:
        return cast(list[dict[str, Any]], all_data)

    # Get remaining pages
    if params is None:
        params = {}

    for page in range(2, total_pages + 1):
        params["page"] = page
        if api_key is not None:
            page_response = _make_request_with_api_key(
                url, api_key, method, params, rate_limiter
            )
        else:
            assert token_storage is not None, (
                "token_storage required when api_key is not set"
            )
            page_response = _cortico_request_with_refresh(
                access_token,
                refresh_token,
                token_storage,
                url,
                user_id,
                method,
                params,
                rate_limiter,
            )
        all_data.extend(page_response.json())

    return cast(list[dict[str, Any]], all_data)


def _refresh_cortico_tokens(
    refresh_token: str, rate_limiter: CorticoRateLimiter | None = None
) -> dict[str, Any]:
    """
    Get new access and refresh tokens from Cortico.

    Args:
        refresh_token: The refresh token to use for the request
        rate_limiter: Optional rate limiter instance

    Returns:
        Dictionary containing the new access and refresh tokens

    Raises:
        SessionExpiredError: If refresh token is invalid/expired
            or no refresh token is available
        NetworkError: If network request fails
        CorticoAPIError: For other API errors
    """
    url = f"{CORTICO_ACCOUNTS_API_BASE_URL}{ENDPOINTS['refresh']}"
    payload = {"refreshToken": refresh_token}

    try:
        logger.info("Attempting to refresh token")
        response = _make_request(
            url, data=payload, method="POST", rate_limiter=rate_limiter
        )

        try:
            response_data = response.json()
        except json.JSONDecodeError:
            logger.error("Could not parse refresh response as JSON")
            response_data = {}

        if response.status_code == 401:
            logger.error(f"Refresh token expired: {response_data}")
            raise SessionExpiredError("Refresh token expired")
        response.raise_for_status()

        if not isinstance(response_data, dict) or "accessToken" not in response_data:
            msg = f"Invalid refresh response format: {response_data}"
            logger.error(msg)
            raise SessionExpiredError("Invalid refresh token response format")
        return response_data

    except requests.exceptions.Timeout:
        logger.error("Token refresh request timed out")
        raise NetworkError("Token refresh request timed out") from None
    except requests.exceptions.ConnectionError:
        logger.error("Failed to connect to authentication service")
        raise NetworkError("Failed to connect to authentication service") from None
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            logger.error(f"Refresh token expired: {e}")
            raise SessionExpiredError("Refresh token expired") from e
        logger.error(f"Token refresh failed: {e}")
        raise CorticoAPIError(f"Token refresh failed: {e.response.status_code}") from e
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during token refresh: {str(e)}")
        raise NetworkError(f"Network error during token refresh: {str(e)}") from e


def _refresh_tokens_with_lock(
    refresh_token: str,
    token_storage: CorticoTokenStorage,
    user_id: int,
    max_retries: int = 3,
    rate_limiter: CorticoRateLimiter | None = None,
) -> str:
    """
    Refresh tokens with lock and exponential backoff.

    Args:
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        user_id: The ID of the user
        max_retries: Maximum number of retries
        rate_limiter: Optional rate limiter instance

    Returns:
        String containing the new access token

    Raises:
        SessionExpiredError: If refresh token is invalid/expired
            or no refresh token is available
        NetworkError: If network request fails
        CorticoAPIError: For other API errors
    """
    # If recently refreshed (in cooldown), wait and return fresh tokens
    if token_storage.is_in_cooldown(user_id):
        logger.info(f"User {user_id} in refresh cooldown, waiting for fresh tokens")
        time.sleep(2)  # Wait for other worker to finish
        fresh_tokens = token_storage.get_tokens(user_id)
        if fresh_tokens:
            return fresh_tokens.get("accessToken", "") or ""

    lock = token_storage.get_token_refresh_lock(user_id)

    for attempt in range(max_retries):
        if lock.acquire(blocking=False):
            # Got lock, should refresh tokens
            try:
                logger.info(
                    f"Acquired lock, refreshing tokens for user {user_id}, "
                    f"attempt {attempt + 1}/{max_retries}"
                )

                latest = token_storage.get_tokens(user_id)
                if latest and latest.get("refreshToken"):
                    refresh_token = latest["refreshToken"]

                new_tokens = _refresh_cortico_tokens(refresh_token, rate_limiter)
                token_storage.store_tokens(new_tokens, user_id)

                return new_tokens.get("accessToken", "") or ""

            except requests.exceptions.HTTPError as e:
                if e.response.status_code == 401:
                    logger.error(f"Refresh token expired: {e}")
                    raise SessionExpiredError("Refresh token expired") from e
                logger.error(f"Token refresh failed: {e}")
                raise CorticoAPIError(
                    f"Token refresh failed: {e.response.status_code}"
                ) from e
            except Exception as e:
                logger.error(f"Token refresh failed: {str(e)}")
                raise SessionExpiredError(
                    "Refreshing tokens failed, logging out"
                ) from e
            finally:
                lock.release()
        else:
            # Another worker is refreshing, wait
            logger.info(
                f"Lock held by another worker, waiting for refresh (attempt "
                f"{attempt + 1}/{max_retries})"
            )

            # Poll for fresh tokens
            for _ in range(15):  # 15 * 0.2 = 3 seconds
                time.sleep(0.2)
                fresh_tokens = token_storage.get_tokens(user_id)
                if (
                    fresh_tokens is not None
                    and fresh_tokens.get("refreshToken") != refresh_token
                ):
                    logger.info(f"Retrieved refreshed tokens for user {user_id}")
                    return fresh_tokens.get("accessToken", "") or ""

            # Tokens still not available after 3 seconds, retry lock acquisition
            logger.warning(
                f"Tokens not available after 3s wait (attempt {attempt + 1})"
            )

    raise SessionExpiredError("Could not obtain tokens after retries")


def get_collection_conversations(
    collection_id: int,
    access_token: str = "",
    api_key: str | None = None,
    refresh_token: str = "",
    token_storage: CorticoTokenStorage | None = None,
    user_id: int = 0,
    rate_limiter: CorticoRateLimiter | None = None,
) -> list[dict[str, Any]]:
    """
    Get conversations by collection ID.

    Args:
        collection_id: The ID of the collection
        access_token: The access token to use for the request
        api_key: The API key to use for the request
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        user_id: The ID of the user
        rate_limiter: Optional rate limiter instance

    Returns:
        List of conversation data
    """
    url = f"{CORTICO_API_V1_BASE_URL}{ENDPOINTS['conversations']}"
    params = {"collection_ids": collection_id}
    return _paginate_cortico_v1_request(
        access_token=access_token,
        refresh_token=refresh_token,
        token_storage=token_storage,
        url=url,
        user_id=user_id,
        params=params,
        rate_limiter=rate_limiter,
        api_key=api_key,
    )


def get_conversation_snippets(
    conversation_id: int,
    access_token: str = "",
    api_key: str | None = None,
    refresh_token: str = "",
    token_storage: CorticoTokenStorage | None = None,
    user_id: int = 0,
    rate_limiter: CorticoRateLimiter | None = None,
) -> list[dict[str, Any]]:
    """
    Get snippets for a conversation.

    Args:
        access_token: The access token to use for the request
        api_key: The API key to use for the request
        conversation_id: The ID of the conversation
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        user_id: The ID of the user
        rate_limiter: Optional rate limiter instance

    Returns:
        List of snippet data
    """
    url = f"{CORTICO_API_V1_BASE_URL}{ENDPOINTS['snippets']}"
    params = {"conversation_ids": conversation_id}
    return _paginate_cortico_v1_request(
        access_token=access_token,
        refresh_token=refresh_token,
        token_storage=token_storage,
        url=url,
        user_id=user_id,
        params=params,
        rate_limiter=rate_limiter,
        api_key=api_key,
    )


def get_cortico_api_key() -> str:
    """
    Get the Cortico API key from AWS Secrets Manager.

    Returns:
        The Cortico API key

    Raises:
        KeyError: If the secret is not found
        botocore.exceptions.ClientError: If the AWS request fails
    """
    secret = get_aws_secret(CORTICO_API_KEY_SECRET_NAME)
    return str(secret[CORTICO_API_KEY_SECRET_NAME])


def get_cortico_conversation_by_id(
    conversation_id: int,
    access_token: str = "",
    api_key: str | None = None,
    refresh_token: str = "",
    token_storage: CorticoTokenStorage | None = None,
    user_id: int = 0,
    rate_limiter: CorticoRateLimiter | None = None,
) -> list[dict[str, Any]]:
    """
    Get conversation by ID.

    Args:
        access_token: The access token to use for the request
        api_key: The API key to use for the request
        conversation_id: The ID of the conversation
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        user_id: The ID of the user
        rate_limiter: Optional rate limiter instance

    Returns:
        List of conversation data
    """
    url = f"{CORTICO_API_V1_BASE_URL}{ENDPOINTS['conversations']}/{conversation_id}"
    return _paginate_cortico_v1_request(
        access_token=access_token,
        api_key=api_key,
        refresh_token=refresh_token,
        token_storage=token_storage,
        url=url,
        user_id=user_id,
        rate_limiter=rate_limiter,
    )


def get_cortico_role_data(
    access_token: str,
    refresh_token: str,
    role_id: int,
    token_storage: CorticoTokenStorage,
    user_id: int,
    rate_limiter: CorticoRateLimiter | None = None,
) -> list[dict[str, Any]]:
    """
    Get role data from the Cortico roles endpoint.

    Args:
        access_token: The access token to use for the request
        refresh_token: The refresh token to use for the request
        role_id: The ID of the role
        token_storage: Token storage instance
        user_id: The ID of the user
        rate_limiter: Optional rate limiter instance

    Returns:
        List of role data
    """
    url = f"{CORTICO_API_V2_BASE_URL}{ENDPOINTS['roles']}/{role_id}"
    response = _cortico_request_with_refresh(
        access_token=access_token,
        refresh_token=refresh_token,
        token_storage=token_storage,
        url=url,
        user_id=user_id,
        rate_limiter=rate_limiter,
    )
    return [cast(dict[str, Any], response.json())]


def get_cortico_user_data(
    access_token: str,
    rate_limiter: CorticoRateLimiter | None = None,
) -> dict[str, Any]:
    """
    Get user data from Cortico's /me endpoint.

    Args:
        access_token: The access token to use for the request

    Returns:
        Dictionary containing the user data
    """
    url = f"{CORTICO_API_V2_BASE_URL}{ENDPOINTS['me']}"
    response = _make_request(url, access_token=access_token, rate_limiter=rate_limiter)
    return cast(dict[str, Any], response.json())


def get_organization_collections(
    organization_id: int,
    access_token: str = "",
    api_key: str | None = None,
    refresh_token: str = "",
    token_storage: CorticoTokenStorage | None = None,
    user_id: int = 0,
    rate_limiter: CorticoRateLimiter | None = None,
) -> list[dict[str, Any]]:
    """
    Get all collections for an organization.

    Args:
        organization_id: The ID of the organization
        access_token: The access token to use for the request
        api_key: The API key to use for the request
        refresh_token: The refresh token to use for the request
        token_storage: Token storage instance
        user_id: The ID of the user
        rate_limiter: Optional rate limiter instance

    Returns:
        List of collection data
    """
    logger.info(f"Getting collections for organization {organization_id}")
    url = f"{CORTICO_API_V1_BASE_URL}{ENDPOINTS['collections']}"
    params = {"organization_ids": organization_id}
    return _paginate_cortico_v1_request(
        access_token=access_token,
        refresh_token=refresh_token,
        token_storage=token_storage,
        url=url,
        user_id=user_id,
        params=params,
        rate_limiter=rate_limiter,
        api_key=api_key,
    )


def login_via_cortico(
    email: str, password: str, rate_limiter: CorticoRateLimiter | None = None
) -> dict[str, Any]:
    """
    Log in a user via Cortico and return the login tokens.

    Args:
        email: The email of the user to login
        password: The password of the user to login

    Returns:
        Dictionary containing the login tokens

    Raises:
        AuthenticationError: If credentials are invalid
        NetworkError: If network request fails
        CorticoAPIError: For other API errors
    """
    url = f"{CORTICO_ACCOUNTS_API_BASE_URL}{ENDPOINTS['login']}"
    payload = {"email": email, "password": password}

    try:
        response = _make_request(
            url, data=payload, method="POST", rate_limiter=rate_limiter
        )
        if response.status_code == 401:
            raise AuthenticationError("Invalid email or password")
        response.raise_for_status()
        return response.json()  # type: ignore[no-any-return]

    except requests.exceptions.Timeout:
        raise NetworkError("Request timed out") from None
    except requests.exceptions.ConnectionError:
        raise NetworkError("Failed to connect to authentication service") from None
    except requests.exceptions.HTTPError as e:
        if e.response.status_code == 401:
            raise AuthenticationError("Invalid email or password") from e
        raise CorticoAPIError(f"API error: {e.response.status_code}") from e
    except requests.exceptions.RequestException as e:
        raise NetworkError(f"Network error: {str(e)}") from e


def logout_via_cortico(
    refresh_token: str, rate_limiter: CorticoRateLimiter | None = None
) -> None:
    """
    Log out a user from Cortico by invalidating their tokens.

    Args:
        refresh_token: The refresh token to use for the request

    Raises:
        NetworkError: If network request fails
        CorticoAPIError: For API errors
    """
    url = f"{CORTICO_ACCOUNTS_API_BASE_URL}{ENDPOINTS['logout']}"
    payload = {"refreshToken": refresh_token}

    try:
        response = _make_request(
            url, data=payload, method="POST", rate_limiter=rate_limiter
        )
        response.raise_for_status()

    except requests.exceptions.Timeout:
        raise NetworkError("Logout request timed out") from None
    except requests.exceptions.ConnectionError:
        raise NetworkError("Failed to connect to authentication service") from None
    except requests.exceptions.HTTPError as e:
        raise CorticoAPIError(f"Logout failed: {e.response.status_code}") from e
    except requests.exceptions.RequestException as e:
        raise NetworkError(f"Network error during logout: {str(e)}") from e
