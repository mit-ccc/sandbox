"""API endpoints for authentication in JavaScript apps."""

from datetime import timedelta

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import create_access_token
from flask_security import auth_required, current_user, roles_required
from flask_security.utils import logout_user

from app.dbutils.accounts import get_user_by_id
from app.errors import (
    AuthenticationError,
    CorticoAPIError,
    NetworkError,
    SessionExpiredError,
)
from app.services.authorization import (
    format_logout_response,
    process_user_login,
    validate_credentials,
    verify_jwt_token,
)
from app.utils.common import mask_email
from app.utils.cortico import logout_via_cortico

auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


@auth_bp.route("/admin-check")
@auth_required()
@roles_required("admin", "super_admin")
def admin_check() -> tuple[Response, int]:
    """
    Return whether the current user is an admin.
    """
    return jsonify({"isAdmin": True}), 200


@auth_bp.route("/debug-auth")
@auth_required()
def debug_auth() -> tuple[Response, int]:
    """
    Debug endpoint to check authentication status and roles.
    """
    from flask_security import current_user

    return jsonify(
        {
            "is_authenticated": current_user.is_authenticated,
            "is_active": current_user.is_active,
            "email": current_user.email,
            "flask_security_roles": [role.name for role in current_user.roles],
            "has_admin_role": current_user.has_role("admin"),
            "has_super_admin_role": current_user.has_role("super_admin"),
            "user_id": current_user.id,
        }
    ), 200


@auth_bp.route("/login", methods=["POST"])
def cortico_login() -> tuple[Response, int]:
    """
    Log in a user via Cortico, creating a new user in the database if they don't exist.
    Uses Flask-Session to store tokens.

    Returns:
        A JSON response with the user's email, roles, and sync status if successful,
        otherwise an error message

    Raises:
        AuthenticationError: If the credentials are invalid
        NetworkError: If the network connection fails
        CorticoAPIError: If the Cortico API returns an error
        Exception: If an unexpected error occurs
    """
    email, password = validate_credentials()
    current_app.logger.info(f"Login attempt for user: {mask_email(email)}")
    try:
        user = process_user_login(email, password)
        # Generate JWT token with expiration time of 1 day
        token = create_access_token(
            identity=str(user.id), expires_delta=timedelta(days=1)
        )
        return (
            jsonify(
                {
                    "token": token,
                    "user": {
                        "email": user.email,
                        "roles": [role.name for role in user.roles],
                    },
                }
            ),
            200,
        )
    except SessionExpiredError:
        current_app.logger.error("Session expired, logging out")
        return cortico_logout()
    except AuthenticationError as e:
        current_app.logger.warning(
            f"Authentication failed for {mask_email(email)}: {e}"
        )
        return jsonify({"error": "Invalid email or password"}), 401
    except NetworkError as e:
        current_app.logger.error(
            f"Network error during login for {mask_email(email)}: {e}"
        )
        return jsonify({"error": "Authentication service unavailable"}), 503
    except CorticoAPIError as e:
        current_app.logger.error(f"Cortico API error for {mask_email(email)}: {e}")
        return jsonify({"error": "Authentication service error"}), 500
    except Exception as e:
        current_app.logger.error(
            f"Unexpected error during login for {mask_email(email)}: {e}"
        )
        return jsonify({"error": "Internal server error"}), 500


@auth_bp.route("/logout", methods=["POST"])
def cortico_logout() -> tuple[Response, int]:
    """
    Log out a user from the application and via Cortico.

    Returns:
        A JSON response with a success message if successful,
        otherwise logs out locally with error message

    Raises:
        Exception: If an unexpected error occurs
    """
    user_email = current_user.email if current_user.is_authenticated else "Unknown"
    user_id = current_user.id if current_user.is_authenticated else -1

    current_app.logger.info(f"Logging out user: {mask_email(user_email)}")

    # Cortico logout
    user_tokens = current_app.token_storage.get_tokens(user_id)
    refresh_token = user_tokens.get("refreshToken", "") if user_tokens else None
    if refresh_token:
        try:
            logout_via_cortico(refresh_token)
        except Exception as e:
            current_app.logger.warning(
                f"Cortico logout failed (continuing anyway): {e}"
            )

    # Sandbox logout
    current_app.token_storage.delete_tokens(user_id)
    if current_user.is_authenticated:
        logout_user()
        current_app.logger.info("User logged out from Flask-Security")

    return format_logout_response("Successfully logged out"), 200


@auth_bp.route("/me")
@auth_required()
def me() -> tuple[Response, int]:
    """
    Return the current user's profile information.
    """
    return (
        jsonify(
            {
                "id": current_user.id,
                "active": current_user.active,
                "email": current_user.email,
                "roles": [role.name for role in current_user.roles],
            }
        ),
        200,
    )


@auth_bp.route("/verify-token", methods=["POST"])
def verify_token() -> tuple[Response, int]:
    """
    Verifies a JWT token and returns user information.

    Returns:
        A JSON response with the user's email, roles, and sync status if authenticated,
        or a 401 error if the session is expired or the token is invalid
    """
    token = request.headers.get("Authorization")
    if not token:
        return format_logout_response("No token provided"), 401

    try:
        user_id = verify_jwt_token()
        if not user_id:
            return format_logout_response("Invalid token, no user associated"), 401

        user = get_user_by_id(user_id)
        if not user:
            return format_logout_response("User not found"), 401

        return (
            jsonify(
                {
                    "valid": True,
                    "user": {
                        "id": user.id,
                        "email": user.email,
                        "roles": [role.name for role in user.roles],
                    },
                },
            ),
            200,
        )
    except Exception as e:
        return format_logout_response(f"Something went wrong: {e}"), 401
