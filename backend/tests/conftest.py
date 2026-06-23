"""Test fixtures."""

import sys
from collections.abc import Generator
from datetime import datetime
from unittest.mock import MagicMock, patch

# Mock boto3 and botocore before any app imports to avoid AWS credential issues
boto3_mock = MagicMock()
botocore_mock = MagicMock()
botocore_exceptions_mock = MagicMock()
# Create a mock ClientError exception class
botocore_exceptions_mock.ClientError = type("ClientError", (Exception,), {})
sys.modules["boto3"] = boto3_mock
sys.modules["boto3.session"] = MagicMock()
sys.modules["botocore"] = botocore_mock
sys.modules["botocore.exceptions"] = botocore_exceptions_mock

# Mock heavy ML libraries before they get imported to avoid crashes in tests
sys.modules["torch"] = MagicMock()
sys.modules["transformers"] = MagicMock()
sentence_transformers_mock = MagicMock()
sentence_transformers_mock.SentenceTransformer = MagicMock
sys.modules["sentence_transformers"] = sentence_transformers_mock

# ruff: noqa: E402
import pytest
from cryptography.fernet import Fernet
from flask import Flask
from flask.testing import FlaskClient
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import Session

from app import create_app, db
from app.models import (
    Account,
    Conversation,
    ConversationGuide,
    Excerpt,
    Media,
    Organization,
    Persona,
    Project,
    Tag,
    Tool,
)
from app.models.enums import MediaType, TagType

from .constants import (
    AUDIO,
    TEST_BOOLEAN,
    TEST_COLOR,
    TEST_DESCRIPTION,
    TEST_GUIDE_STATUS,
    TEST_GUIDE_TYPE,
    TEST_MS_FROM_CONVO_END,
    TEST_MS_FROM_CONVO_START,
    TEST_NAME,
    TEST_ORDER_INDEX,
    TEST_RECORDING_PLATFORM,
    TEST_TITLE,
    TEST_TOOL_STATUS,
    TEST_TYPE,
    TEST_VISIBILITY,
)


@pytest.fixture(scope="session", autouse=True)
def mock_aws_secrets() -> Generator[None, None, None]:
    """Mock AWS Secrets Manager for all tests."""
    # Generate a test Fernet key
    test_fernet_key = Fernet.generate_key().decode()

    def get_test_secret(secret_name: str) -> dict[str, str]:
        """Get a test secret from the AWS Secrets Manager."""
        match secret_name:
            case "cortico_token_encryption_key":
                return {"cortico_token_encryption_key": test_fernet_key}
            case "token_encryption_key":
                return {"token_encryption_key": test_fernet_key}
            case "openai_api_key":
                return {"openai_api_key": "test-openai-key"}
            case _:
                return {}

    # Patch get_aws_secret in all locations where it's imported
    with (
        patch("app.utils.common.get_aws_secret", side_effect=get_test_secret),
        patch(
            "app.utils.cortico.token_storage.get_aws_secret",
            side_effect=get_test_secret,
        ),
        patch("app.utils.forage.get_aws_secret", side_effect=get_test_secret),
    ):
        yield


@pytest.fixture(scope="session")
def app() -> Generator[Flask, None, None]:
    """Get the app and update for testing configurations."""
    app = create_app(
        config_override={
            "TESTING": True,
            "SQLALCHEMY_DATABASE_URI": "sqlite:///:memory:",
            "SECRET_KEY": "test-secret-key",
            "SECURITY_PASSWORD_SALT": "test-salt",
            "WTF_CSRF_ENABLED": False,
            "OPENAI_API_KEY_SECRET_NAME": "openai_api_key",
            "CORS_ORIGINS": "*",
        }
    )
    with app.app_context():
        yield app


@pytest.fixture(scope="session")
def client(app: Flask) -> FlaskClient:
    """Create a test client for the app. Useful for testing API endpoints."""
    return app.test_client()


@pytest.fixture(scope="session")
def _db(app: Flask) -> Generator[SQLAlchemy, None, None]:
    """Create the database schema once for the test session."""
    db.create_all()
    try:
        yield db
    finally:
        # Clean up
        db.session.remove()
        db.drop_all()
        db.engine.dispose()  # Close all connections in the pool


@pytest.fixture(scope="function")
def db_session(_db: SQLAlchemy) -> Generator[Session, None, None]:
    """Run each test in a transaction and roll it back after."""
    connection = _db.engine.connect()
    transaction = connection.begin()

    # Create a new session bound to the connection
    from sqlalchemy.orm import sessionmaker

    SessionLocal = sessionmaker(bind=connection)
    session = SessionLocal()

    original_session = _db.session
    _db.session = session  # type: ignore[assignment]

    try:
        yield session
    finally:
        session.close()

        # Check if transaction is still active before rolling back
        if transaction.is_valid:
            transaction.rollback()
        connection.close()

        # Restore the original session
        _db.session = original_session


@pytest.fixture(scope="function")
def account(db_session: Session) -> Account:
    """Create a test account."""
    account = Account(email="fixture@test.com", active=TEST_BOOLEAN)
    db_session.add(account)
    db_session.flush()
    return account


@pytest.fixture(scope="function")
def organization(db_session: Session) -> Organization:
    """Create a test organization."""
    organization = Organization(name="Fixture Org")
    db_session.add(organization)
    db_session.flush()
    return organization


@pytest.fixture(scope="function")
def audio(db_session: Session) -> Media:
    """Create test media."""
    media = Media(
        name=TEST_NAME, type=MediaType(AUDIO), s3_link="https://fixture.com/media.mp3"
    )
    db_session.add(media)
    db_session.flush()
    return media


@pytest.fixture(scope="function")
def image(db_session: Session) -> Media:
    """Create test image."""
    image = Media(
        name=TEST_NAME, type=MediaType("image"), s3_link="https://fixture.com/image.jpg"
    )
    db_session.add(image)
    db_session.flush()
    return image


@pytest.fixture(scope="function")
def project(
    db_session: Session, organization: Organization, account: Account
) -> Project:
    """Create a test project."""
    project = Project(
        name="Fixture Project", organization=organization, accounts=[account]
    )
    db_session.add(project)
    db_session.flush()
    return project


@pytest.fixture(scope="function")
def conversation(db_session: Session, project: Project) -> Conversation:
    """Create a test conversation."""
    conversation = Conversation(
        title=TEST_TITLE,
        recording_platform=TEST_RECORDING_PLATFORM,
        last_updated=datetime.now(),
        cortico_id=5,
        projects=[project],
    )
    db_session.add(conversation)
    db_session.flush()
    return conversation


@pytest.fixture(scope="function")
def conversation_guide(
    db_session: Session, account: Account, project: Project
) -> ConversationGuide:
    """Create a test conversation guide."""
    conversation_guide = ConversationGuide(
        title="Fixture Guide",
        description=TEST_DESCRIPTION,
        type=TEST_GUIDE_TYPE,
        status=TEST_GUIDE_STATUS,
        visibility=TEST_VISIBILITY,
        creator_account=account,
        project=project,
    )
    db_session.add(conversation_guide)
    db_session.flush()
    return conversation_guide


@pytest.fixture(scope="function")
def persona(db_session: Session, account: Account) -> Persona:
    """Create test persona."""
    persona = Persona(name=TEST_NAME, account=account)
    db_session.add(persona)
    db_session.flush()
    return persona


@pytest.fixture(scope="function")
def structural_tag(db_session: Session, account: Account, project: Project) -> Tag:
    """Create a test tag."""
    tag = Tag(
        name="Fixture Structural Tag",
        description=TEST_DESCRIPTION,
        type=TagType(TEST_TYPE),
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
    )
    db_session.add(tag)
    db_session.flush()
    return tag


@pytest.fixture(scope="function")
def identity_tag(db_session: Session, account: Account, project: Project) -> Tag:
    """Create a test tag."""
    tag = Tag(
        name="Fixture Identity Tag",
        description=TEST_DESCRIPTION,
        type=TagType("identity"),
        color=TEST_COLOR,
        display_order_index=TEST_ORDER_INDEX,
        creator_account=account,
        project=project,
    )
    db_session.add(tag)
    db_session.flush()
    return tag


@pytest.fixture(scope="function")
def excerpt(
    db_session: Session,
    audio: Media,
    conversation: Conversation,
    account: Account,
    persona: Persona,
) -> Excerpt:
    """Create a test excerpt."""
    excerpt = Excerpt(
        start_ms_from_convo_start=TEST_MS_FROM_CONVO_START,
        end_ms_from_convo_start=TEST_MS_FROM_CONVO_END,
        transcript={"text": "This is a fixture transcript."},
        transformed=TEST_BOOLEAN,
        automatically_generated=TEST_BOOLEAN,
        visibility=TEST_VISIBILITY,
        last_updated=datetime.now(),
        audio=audio,
        conversation_record=conversation,
        creator_account=account,
        primary_speaker_persona=persona,
    )
    db_session.add(excerpt)
    db_session.flush()
    return excerpt


@pytest.fixture(scope="function")
def tool(db_session: Session) -> Tool:
    """Create a test tool."""
    tool = Tool(name=TEST_NAME, status=TEST_TOOL_STATUS)
    db_session.add(tool)
    db_session.flush()
    return tool
