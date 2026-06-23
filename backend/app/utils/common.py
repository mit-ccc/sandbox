"""Common utilities for the application."""

import json
import logging
import os
import re
from typing import Any, Protocol

import boto3
import jwt
import pandas as pd
from botocore.exceptions import ClientError
from flask import current_app

# Sync lock constants
SYNC_LOCK_TYPE = "cortico-sync"
ORGANIZATION_SYNC_LOCK_TYPE = f"organization-{SYNC_LOCK_TYPE}"
COLLECTION_SYNC_LOCK_TYPE = f"collection-{SYNC_LOCK_TYPE}"

# Data processing constants
COLLECTION_RESOURCE_TYPE = "collection"
CORPUS_RESOURCE_TYPE = "corpus"  # corpus of cortico collections


def mask_email(email: str) -> str:
    """Return a partially redacted email safe for logging."""
    if "@" not in email:
        return email[:5] + "***"
    handle, domain = email.split("@", 1)
    return handle[:5] + "***@" + domain


class Logger(Protocol):
    """Protocol for logger interface."""

    def debug(
        self,
        msg: object,
        *args: object,
        exc_info: bool | tuple[type[BaseException], BaseException, None] | None = None,
        extra: dict[str, object] | None = None,
        stack_info: bool = False,
        stacklevel: int = 1,
    ) -> None: ...
    def error(
        self,
        msg: object,
        *args: object,
        exc_info: bool | tuple[type[BaseException], BaseException, None] | None = None,
        extra: dict[str, object] | None = None,
        stack_info: bool = False,
        stacklevel: int = 1,
    ) -> None: ...
    def info(
        self,
        msg: object,
        *args: object,
        exc_info: bool | tuple[type[BaseException], BaseException, None] | None = None,
        extra: dict[str, object] | None = None,
        stack_info: bool = False,
        stacklevel: int = 1,
    ) -> None: ...
    def warning(
        self,
        msg: object,
        *args: object,
        exc_info: bool | tuple[type[BaseException], BaseException, None] | None = None,
        extra: dict[str, object] | None = None,
        stack_info: bool = False,
        stacklevel: int = 1,
    ) -> None: ...


def _get_lock_key(lock_type: str, object_id: int) -> str:
    """
    Get a lock key for a sync operation.

    Args:
        lock_type: The type of lock operation
        object_id: The ID of the object to lock

    Returns:
        A lock key for the sync operation
    """
    return f"{lock_type}:{object_id}"


def convert_results_to_csv(results: list[dict[str, Any]]) -> bytes:
    """
    Convert results to a CSV file.

    Args:
        results: The results to convert

    Returns:
        The encoded CSV
    """
    return pd.DataFrame(results).to_csv(index=False).encode("utf-8")


def decode_jwt_token(secret_key: str, token: str) -> dict[str, Any] | None:
    """
    Decode a JWT token and return the user ID.

    Args:
        token: The JWT token to decode

    Returns:
        The user payload
    """
    if token and token.strip() and token.startswith("Bearer "):
        token = token.strip()[7:]
        try:
            payload = jwt.decode(token, secret_key, algorithms=["HS256"])
            return payload
        except (
            jwt.ExpiredSignatureError,
            jwt.InvalidTokenError,
            jwt.exceptions.DecodeError,
        ):
            return None
    return None


def get_aws_secret(secret_name: str) -> dict[str, Any]:
    """
    Get a secret from AWS Secrets Manager.

    Returns:
        The secret
    """
    region_name = os.environ.get("AWS_REGION")

    # Create a Secrets Manager client
    session = boto3.session.Session()
    client = session.client(service_name="secretsmanager", region_name=region_name)

    try:
        get_secret_value_response = client.get_secret_value(SecretId=secret_name)
    except ClientError as e:
        raise e

    secret_string = get_secret_value_response["SecretString"]
    return json.loads(secret_string)  # type: ignore[no-any-return]


def get_default_logger(name: str) -> Logger:
    """
    Get a default logger instance.

    Args:
        name: The name of the logger

    Returns:
        The logger instance
    """
    return logging.getLogger(name)


def is_lock_in_progress(lock_type: str, object_id: int) -> bool:
    """
    Check if a lock is currently in progress for this object.

    Args:
        lock_type: The type of lock operation (the prefix of the lock key)
        object_id: The ID of the object to check

    Returns:
        True if the lock is in progress, False otherwise
    """
    lock_key = _get_lock_key(lock_type, object_id)
    current_app.logger.info(f"Checking if lock is in progress for {lock_key}...")
    return bool(current_app.redis.exists(lock_key))


def release_lock(lock_type: str, object_id: int) -> None:
    """
    Release a lock in Redis.

    Args:
        lock_type: The type of lock operation
        object_id: The ID of the object to release the lock for
    """
    lock_key = _get_lock_key(lock_type, object_id)
    current_app.redis.delete(lock_key)


def replace_commas(match: re.Match) -> str:
    """
    Remove parentheses and commas, preserve spacing.

    Args:
        match: The match to replace

    Returns:
        The replaced match
    """
    chars_to_remove = {ord(c): None for c in "(),"}
    return " ".join(match.group(0).translate(chars_to_remove).split())


def set_lock(lock_type: str, object_id: int, timeout: int = 1800) -> bool:
    """
    Set a lock in Redis.

    Args:
        lock_type: The type of lock operation
        object_id: The ID of the object to lock
        timeout: The timeout for the lock

    Returns:
        True if the lock was set, False otherwise
    """
    lock_key = _get_lock_key(lock_type, object_id)
    acquired = current_app.redis.set(lock_key, "1", ex=timeout, nx=True)
    if acquired is None:
        current_app.logger.info(
            f"Lock {lock_type} for {object_id} already in progress, skipping"
        )
    return acquired is not None
