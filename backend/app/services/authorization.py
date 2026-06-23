"""Services for authentication."""

from flask import Response, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from flask_jwt_extended.exceptions import JWTExtendedException
from flask_security import login_user
from jwt.exceptions import ExpiredSignatureError

from app.dbutils.accounts import create_or_update_user, get_user_by_id
from app.errors import AuthenticationError, SessionExpiredError
from app.models import Account
from app.services.cortico_sync_tasks import sync_user
from app.utils.common import mask_email
from app.utils.cortico import get_cortico_user_data, login_via_cortico


def format_logout_response(error: str) -> Response:
    """
    Format the logout response, including a redirect to the login page.

    Args:
        error: The error message to display

    Returns:
        A Response object
    """
    return jsonify(  # type: ignore[no-any-return]
        {
            "error": error,
            "action": "redirect",
            "url": "/login",
        }
    )


def process_user_login(email: str, password: str) -> Account:
    """
    Process a user login.

    Args:
        email: The email of the user
        password: The password of the user

    Returns:
        The user object

    Raises:
        SessionExpiredError: If the session is expired
        AuthenticationError: If user processing fails
    """
    # Get tokens from Cortico
    login_tokens = login_via_cortico(email, password)

    try:
        # Get or create user
        user_data = get_cortico_user_data(
            access_token=login_tokens["accessToken"],
            rate_limiter=current_app.rate_limiter,
        )
        user = create_or_update_user(
            email=email,
            cortico_id=user_data["id"],
            first_name=user_data["first_name"],
            last_name=user_data["last_name"],
        )

        # Save tokens
        current_app.token_storage.store_tokens(login_tokens, user.id)

    except SessionExpiredError:
        raise
    except Exception as e:
        raise AuthenticationError(f"Error getting user data: {e}") from e

    # Log in user via Flask-Security
    login_user(user)
    current_app.logger.info(f"Successfully logged in user: {mask_email(email)}")

    # Start asynchronous background sync
    user_roles = user_data.get("roles", [])
    user_organizations = user_data.get("organizations", [])
    sync_user.delay(user.id, user_organizations, user_roles)
    current_app.logger.info(f"Background sync started for user: {mask_email(email)}")

    return user


def validate_credentials() -> tuple[str, str]:
    """
    Validate the login request data from the current request.

    Returns:
        A tuple of the email and password

    Raises:
        AuthenticationError: If validation fails
    """
    data = request.get_json()
    if not data:
        raise AuthenticationError("Request must contain JSON data")

    email = data.get("email", "").strip()
    password = data.get("password", "")

    if not email or not password:
        raise AuthenticationError("Email and password are required")

    return email, password


def verify_jwt_token(optional: bool = False) -> int | None:
    """
    Verify a JWT token.

    Args:
        optional: Whether to allow public access

    Returns:
        The user ID if the token is valid, None otherwise
    """
    try:
        token = request.headers.get("Authorization")
        if not token:
            return None
        verify_jwt_in_request(locations=["headers"], optional=optional)
        return int(get_jwt_identity())
    except (JWTExtendedException, ExpiredSignatureError) as e:
        current_app.logger.warning(f"JWT verification failed: {str(e)}")
        return None
    except Exception as e:
        current_app.logger.error(f"Error in JWT verification: {e}")
        raise


def verify_jwt_token_and_get_user(optional: bool = False) -> Account | None:
    """
    Verify a JWT token and return the user object.

    Args:
        optional: Whether to allow public access

    Returns:
        The user object if the token is valid, None otherwise
    """
    user_id = verify_jwt_token(optional=optional)
    if user_id:
        return get_user_by_id(user_id)
    return None
