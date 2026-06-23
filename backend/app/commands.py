"""Custom Flask CLI commands for the application."""

import uuid

import click
from flask import current_app
from flask.cli import with_appcontext
from sqlalchemy.exc import SQLAlchemyError

from app.dbutils.projects import (
    get_organization_by_name,
    get_organizations_by_tool_name,
    get_projects_by_organization_id,
)
from app.dbutils.tools import get_tool_by_name
from app.models import db
from app.services.forage_processing_tasks import sync_and_process_corpus
from app.utils.common import CORPUS_RESOURCE_TYPE
from app.utils.cortico import get_cortico_api_key

FORAGE_TOOL_NAME = "Forage"

SUPER_ADMIN_ROLE_NAME = "super_admin"
ADMIN_ROLE_NAME = "admin"


@click.command("init-db")
@with_appcontext
def init_db() -> None:
    """Initialize the database with default super admin role."""
    user_datastore = current_app.user_datastore

    # Create default super admin role if it doesn't exist
    if not user_datastore.find_role("super_admin"):
        user_datastore.create_role(
            name=SUPER_ADMIN_ROLE_NAME,
            resource="system",
            resource_cortico_id=0,
            cortico_id=0,
        )

    db.session.commit()
    click.echo("Initialized the database with default super admin role.")


@click.command("add-super-admin-role")
@click.argument("email")
@with_appcontext
def add_super_admin_role(email: str) -> None:
    """
    Add super admin role to an existing user.

    Args:
        email: The email of the user to add the super admin role to
    """
    user_datastore = current_app.extensions["security"].datastore

    # Get the user
    user = user_datastore.find_user(email=email)
    if not user:
        click.echo(f"User {email} not found!")
        return

    # Get or create super admin role
    super_admin_role = user_datastore.find_role("super_admin")
    if not super_admin_role:
        super_admin_role = user_datastore.create_role(
            name="super_admin", resource="system", resource_cortico_id=0
        )

    # Add role if not already present
    if super_admin_role not in user.roles:
        user.roles.append(super_admin_role)
        db.session.commit()
        click.echo(f"Super admin role added to {email}!")
    else:
        click.echo(f"User {email} already has super admin role")


@click.command("create-admin")
@click.argument("email")
@click.argument("organization_name")
@click.option("--user_cortico_id", type=int)
@with_appcontext
def create_admin(
    email: str,
    organization_name: str,
    user_cortico_id: int | None = None,
) -> None:
    """
    Create an admin user for a given organization.

    Args:
        email (str): The email of the admin user
        organization_name (str): The name of the organization
        user_cortico_id (int | None): The Cortico ID of the admin user
    """
    user_datastore = current_app.extensions["security"].datastore

    # Get organization
    organization = get_organization_by_name(organization_name)
    if not organization:
        raise click.ClickException(f"Organization {organization_name} not found")

    # Get admin role for organization
    admin_role = user_datastore.find_role(
        ADMIN_ROLE_NAME, resource_cortico_id=organization.cortico_id
    )
    if not admin_role:
        admin_role = user_datastore.create_role(
            name=ADMIN_ROLE_NAME,
            resource="organization",
            resource_cortico_id=organization.cortico_id,
            organization=organization,
        )
        db.session.flush()

    # Create admin user
    admin_user = user_datastore.find_user(email=email)
    if admin_user and admin_role not in admin_user.roles:
        admin_user.roles.append(admin_role)
    elif not admin_user:
        admin_user = user_datastore.create_user(
            email=email,
            cortico_id=user_cortico_id,
            roles=[admin_role],
            active=True,
            fs_uniquifier=str(uuid.uuid4()),
        )
    else:
        click.echo(
            f"Admin user {email} already exists for organization {organization_name}"
        )

    db.session.commit()
    click.echo(
        f"Admin user {email} created successfully for organization {organization_name}!"
    )


@click.command("create-super-admin")
@click.argument("email")
@click.option("--cortico_id", type=int)
@with_appcontext
def create_super_admin(email: str, cortico_id: int | None = None) -> None:
    """
    Create a super admin user. Only CCC folks should be super admins.
    Super admins can create and manage all organizations and users.

    Args:
        email (str): The email of the super admin user
        cortico_id (int | None): The Cortico ID of the super admin user
    """
    try:
        user_datastore = current_app.extensions["security"].datastore

        # Create super admin role if it doesn't exist
        super_admin_role = user_datastore.find_role(SUPER_ADMIN_ROLE_NAME)
        if not super_admin_role:
            super_admin_role = user_datastore.create_role(
                name=SUPER_ADMIN_ROLE_NAME, resource="system", resource_cortico_id=0
            )

        user = user_datastore.find_user(email=email)
        if not user:
            # Create new user with super admin role
            user = user_datastore.create_user(
                email=email,
                cortico_id=cortico_id,
                roles=[super_admin_role],
                active=True,
                fs_uniquifier=str(uuid.uuid4()),
            )
        else:
            # Add super admin role to existing user if it doesn't have it
            if super_admin_role not in user.roles:
                user.roles.append(super_admin_role)
            else:
                click.echo(f"Super admin user {email} already exists.")

        db.session.commit()
        click.echo(f"Super admin user {email} created successfully!")

    except SQLAlchemyError:
        db.session.rollback()
        raise
    except Exception:
        db.session.rollback()
        raise


@click.command("resync-org-corpora")
@click.argument("organization_name")
@with_appcontext
def resync_org_corpora(organization_name: str) -> None:
    """
    Resync all corpora for a specific organization.

    Args:
        organization_name: The name of the organization to resync
    """
    try:
        api_key = get_cortico_api_key()
    except Exception as e:
        raise click.ClickException(f"Failed to retrieve API key: {e}") from e

    org = get_organization_by_name(organization_name)
    if not org:
        raise click.ClickException(f"Organization '{organization_name}' not found")

    org_tool_names = {tool.name for tool in org.tools}
    if FORAGE_TOOL_NAME not in org_tool_names:
        forage_tool = get_tool_by_name(FORAGE_TOOL_NAME)
        if not forage_tool:
            raise click.ClickException("Forage tool not found in DB")
        org.tools.append(forage_tool)
        db.session.commit()
        click.echo(f"Added Forage tool to '{organization_name}'.")

    projects = get_projects_by_organization_id(org.id)
    corpora = [
        project
        for project in projects
        if project.cortico_resource_type == CORPUS_RESOURCE_TYPE
    ]
    if not corpora:
        click.echo(f"No corpora found for organization '{organization_name}'.")
        return

    for corpus in corpora:
        sync_and_process_corpus.delay(corpus.id, 0, api_key)
        click.echo(f"Enqueued resync for corpus: {corpus.name} (id={corpus.id})")

    click.echo(f"Enqueued resync for {len(corpora)} corpora for '{organization_name}'.")


@click.command("resync-all-corpora")
@with_appcontext
def resync_all_corpora() -> None:
    """
    Resync all corpora for organizations with the Forage tool.

    Enqueues `sync_and_process_corpus` for every corpus across all Forage-enabled
    organizations, using the CCC machine user Cortico API key. Useful after adding
    new fields that require reprocessing existing speaker turn data.
    """
    try:
        api_key = get_cortico_api_key()
    except Exception as e:
        raise click.ClickException(f"Failed to retrieve API key: {e}") from e

    orgs = get_organizations_by_tool_name("Forage")
    if not orgs:
        click.echo("No organizations with the Forage tool found.")
        return

    total = 0
    for org in orgs:
        projects = get_projects_by_organization_id(org.id)
        corpora = [
            p for p in projects if p.cortico_resource_type == CORPUS_RESOURCE_TYPE
        ]
        for corpus in corpora:
            sync_and_process_corpus.delay(corpus.id, 0, api_key)
            click.echo(f"Enqueued resync for corpus: {corpus.name} (id={corpus.id})")
            total += 1

    click.echo(f"Enqueued resync for {total} corpora across {len(orgs)} organizations.")
