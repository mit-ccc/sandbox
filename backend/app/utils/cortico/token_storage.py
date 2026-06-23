"""Redis-based token storage for Cortico API tokens with encryption."""

import json
import logging
from typing import Any

import redis
from cryptography.fernet import Fernet, InvalidToken

from app.utils.common import Logger, get_aws_secret, get_default_logger


class CorticoTokenStorage:
    """Redis-based token storage for Cortico API tokens with encryption."""

    def __init__(
        self,
        redis_client: redis.Redis,
        logger: Logger | logging.Logger | None = None,
        token_expiry: int = 3600,
    ) -> None:
        """
        Initialize Redis connection and encryption.

        Args:
            redis_client: Redis client
            logger: Logger instance (will use stdlib logging if None)
            token_expiry: Token expiration time in seconds (default 1 hour)
        """
        self.redis_client = redis_client
        self.token_expiry = token_expiry
        self.logger = logger or get_default_logger(__name__)

        # Initialize encryption
        self.fernet = self._initialize_fernet()

    def _get_key(self, user_id: int) -> str:
        """
        Get Redis key for user tokens.

        Args:
            user_id: The ID of the user

        Returns:
            The Redis key for user tokens
        """
        return f"cortico_tokens:{user_id}"

    def _initialize_fernet(self) -> Fernet:
        """
        Initialize Fernet encryption with the key from AWS Secrets Manager.

        Returns:
            The Fernet encryption object
        """
        secret_name = "cortico_token_encryption_key"
        secret = get_aws_secret(secret_name)
        key = str(secret[secret_name])
        return Fernet(key.encode())

    def delete_tokens(self, user_id: int) -> None:
        """
        Delete tokens from Redis.

        Args:
            user_id: The ID of the user
        """
        key = self._get_key(user_id)
        self.redis_client.delete(key)

    def get_token_refresh_lock(
        self,
        user_id: int,
        blocking_timeout: int = 10,
        timeout: int = 30,
    ) -> redis.lock.Lock:
        """
        Get a distributed lock for token refresh operations.

        Args:
            user_id: The ID of the user
            timeout: How long the lock is valid (seconds)
            blocking_timeout: How long to wait to acquire lock (seconds)

        Returns:
            Redis Lock object
        """
        lock_key = f"cortico_token_refresh_lock:{user_id}"
        return self.redis_client.lock(  # type: ignore[no-any-return]
            lock_key, timeout=timeout, blocking_timeout=blocking_timeout
        )

    def get_tokens(self, user_id: int) -> dict[str, Any] | None:
        """
        Get and decrypt tokens from Redis.

        Args:
            user_id: The ID of the user

        Returns:
            Dictionary containing tokens if found, None otherwise

        Raises:
            TokenEncryptionError: If decryption fails
        """
        key = self._get_key(user_id)
        encrypted_data = self.redis_client.get(key)

        if not encrypted_data:
            return None

        try:
            # Decrypt and parse JSON
            decrypted_data = self.fernet.decrypt(encrypted_data)  # type: ignore[arg-type]
            return json.loads(decrypted_data)  # type: ignore[no-any-return]

        except InvalidToken as e:
            error_msg = f"Invalid or expired token encryption for user {user_id}"
            self.logger.error(error_msg)
            # Delete invalid tokens
            self.delete_tokens(user_id)
            raise TokenEncryptionError(error_msg) from e

        except Exception as e:
            error_msg = f"Failed to decrypt tokens for user {user_id}: {str(e)}"
            self.logger.error(error_msg)
            raise TokenEncryptionError(error_msg) from e

    def is_in_cooldown(self, user_id: int) -> bool:
        """
        Check if tokens were recently refreshed (within cooldown period).

        Args:
            user_id: The ID of the user

        Returns:
            True if tokens were recently refreshed, False otherwise
        """
        cooldown_key = f"cortico_tokens_cooldown:{user_id}"
        return bool(self.redis_client.exists(cooldown_key))

    def store_tokens(self, tokens: dict[str, Any], user_id: int) -> None:
        """
        Store encrypted tokens in Redis with expiration.

        Args:
            user_id: The ID of the user
            tokens: Dictionary containing access and refresh tokens

        Raises:
            TokenEncryptionError: If encryption fails
        """
        try:
            # Convert tokens to JSON and encrypt
            tokens_json = json.dumps(tokens)
            encrypted_data = self.fernet.encrypt(tokens_json.encode())

            # Store in Redis
            key = self._get_key(user_id)
            self.redis_client.setex(
                name=key, time=self.token_expiry, value=encrypted_data
            )

            # Set 5 second cooldown to avoid race conditions
            cooldown_key = f"cortico_tokens_cooldown:{user_id}"
            self.redis_client.setex(cooldown_key, 5, "1")

        except Exception as e:
            error_msg = (
                f"Failed to encrypt and store tokens for user {user_id}: {str(e)}"
            )
            self.logger.error(error_msg)
            raise TokenEncryptionError(error_msg) from e


class TokenStorageError(Exception):
    """Base exception for token storage errors."""

    pass


class TokenEncryptionError(TokenStorageError):
    """Raised when token encryption/decryption fails."""

    pass
