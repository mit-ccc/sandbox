"""Project and organization related database utilities."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.exc import MultipleResultsFound, SQLAlchemyError
from sqlalchemy.orm import selectinload

from app.dbutils.utils import managed_commit
from app.models import Account, Conversation, Organization, Project, Tool, db
from app.utils.common import CORPUS_RESOURCE_TYPE, get_default_logger

logger = get_default_logger(__name__)


def add_user_to_project(project: Project, user: Account, commit: bool = True) -> None:
    """
    Add a user to a project.

    Args:
        project: The project to add the user to
        user: The user to add to the project
        commit: Whether to commit the transaction (default: True)

    Raises:
        ValueError: If project or user is missing
        SQLAlchemyError: If database operation fails
    """
    with managed_commit(commit):
        if user not in project.accounts:
            project.accounts.append(user)
            db.session.add(project)


def create_organization(
    cortico_id: int, name: str, commit: bool = True, description: str | None = None
) -> Organization:
    """
    Create an organization.

    Args:
        cortico_id: The Cortico ID of the organization
        name: The name of the organization
        commit: Whether to commit the transaction (default: True)
        description: The description of the organization

    Returns:
        The created organization

    Raises:
        SQLAlchemyError: If database operation fails
    """
    organization_data = {
        "cortico_id": cortico_id,
        "description": description,
        "name": name.strip(),
    }
    with managed_commit(commit):
        organization = Organization(**organization_data)
        db.session.add(organization)
    return organization


def create_project(
    accounts: list[Account],
    name: str,
    organization: Organization,
    commit: bool = True,
    context_window: int | None = None,
    conversations: list[Conversation] | None = None,
    cortico_resource_id: int | None = None,
    cortico_resource_type: str | None = None,
    description: str | None = None,
    faiss_index: bytes | None = None,
    parent_project: Project | None = None,
    processing: bool | None = None,
) -> Project:
    """
    Create a project.

    Args:
        accounts: The accounts to associate with the project
        name: The name of the project
        organization: The organization to associate with the project
        commit: Whether to commit the transaction (default: True)
        context_window: The context window for a Forage corpus project
        conversations: The conversations to associate with the project
        cortico_resource_id: The Cortico ID of the resource
        cortico_resource_type: The type of Cortico resource (e.g. "collection")
        description: The description of the project
        faiss_index: The FAISS index for a Forage corpus project
        parent_project: The parent project to associate with the project
        processing: The processing status of the project

    Returns:
        The created project

    Raises:
        SQLAlchemyError: If database operation fails
    """
    if not name or not name.strip():
        raise ValueError("Project name is required")

    project_data = {
        "accounts": accounts,
        "cortico_id": cortico_resource_id,
        "cortico_resource_type": cortico_resource_type,
        "context_window": context_window,
        "description": description,
        "faiss_index": faiss_index,
        "name": name.strip(),
        "parent_project": parent_project,
        "organization": organization,
        "processing": processing,
    }
    with managed_commit(commit):
        project = Project(**project_data)
        if conversations:
            project.conversations.extend(conversations)
        db.session.add(project)
    return project


def delete_project(project_id: int, commit: bool = True) -> None:
    """
    Delete a project.

    Args:
        project_id: The ID of the project to delete
        commit: Whether to commit the transaction (default: True)

    Raises:
        ValueError: If project is not found
        SQLAlchemyError: If database operation fails
    """
    project = get_project_by_id(project_id)
    if not project:
        raise ValueError(f"Project with id {project_id} not found")
    with managed_commit(commit):
        db.session.delete(project)


def get_forage_corpus_projects() -> Sequence[Project]:
    """
    Get all corpus projects for organizations with access to Forage.

    Returns:
        Sequence[Project]: the corpus projects
    """
    query = (
        select(Project)
        .join(Project.organization)
        .join(Organization.tools)
        .where(Tool.name == "Forage")
        .where(Project.cortico_resource_type == CORPUS_RESOURCE_TYPE)
    )
    return db.session.execute(query).scalars().all()


def get_or_create_organization(cortico_id: int, organization_name: str) -> Organization:
    """
    Get an organization by name or create it if it doesn't exist.

    Args:
        cortico_id: The Cortico ID of the organization
        organization_name: The name of the organization

    Returns:
        The organization object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    organization_name = organization_name.strip()
    if not organization_name:
        raise ValueError("Organization name is required")

    try:
        organization = get_organization_by_name(organization_name)
        if not organization:
            organization = create_organization(
                cortico_id=cortico_id, name=organization_name, commit=True
            )
        else:
            update_organization(
                organization=organization, commit=True, cortico_id=cortico_id
            )
        return organization
    except SQLAlchemyError:
        db.session.rollback()
        raise


def get_or_create_project(
    accounts: list[Account],
    organization: Organization,
    project_name: str,
    context_window: int | None = None,
    conversations: list[Conversation] | None = None,
    cortico_resource_id: int | None = None,
    cortico_resource_type: str | None = None,
    description: str | None = None,
    faiss_index: bytes | None = None,
    parent_project: Project | None = None,
    processing: bool | None = None,
) -> Project:
    """
    Get a project by Cortico ID or create it if it doesn't exist.

    Args:
        accounts: The accounts to associate with the project
        organization: The organization to associate with the project
        project_name: The name of the project
        context_window: The context window for a Forage corpus project
        conversations: The conversations to associate with the project
        cortico_resource_id: The Cortico ID of the resource
        cortico_resource_type: The type of Cortico resource (e.g. "collection")
        description: The description of the project
        faiss_index: The FAISS index for a Forage corpus project
        parent_project: The parent project to associate with the project
        processing: The processing status of the project

    Returns:
        The project object

    Raises:
        ValueError: If required parameters are missing
        SQLAlchemyError: If database operation fails
    """
    if not project_name or not project_name.strip():
        raise ValueError("Project name is required")

    try:
        if cortico_resource_type and cortico_resource_id:
            project = get_project_by_resource_type_and_cortico_id(
                cortico_resource_type=cortico_resource_type,
                project_cortico_id=cortico_resource_id,
            )
        elif cortico_resource_type and project_name:
            project = get_project_by_resource_type_and_name(
                cortico_resource_type, project_name
            )
        elif cortico_resource_id:
            project = get_project_by_cortico_id(cortico_resource_id)
        else:
            project = get_project_by_name(project_name, organization.id)

        if not project:
            project = create_project(
                accounts=accounts,
                name=project_name,
                organization=organization,
                commit=True,
                context_window=context_window,
                conversations=conversations,
                cortico_resource_id=cortico_resource_id,
                cortico_resource_type=(
                    cortico_resource_type.strip() if cortico_resource_type else None
                ),
                description=description,
                faiss_index=faiss_index,
                parent_project=parent_project,
                processing=processing,
            )
        else:
            update_project(
                project=project,
                accounts=accounts,
                commit=True,
                context_window=context_window,
                conversations=conversations,
                cortico_resource_id=cortico_resource_id,
                cortico_resource_type=(
                    cortico_resource_type.strip() if cortico_resource_type else None
                ),
                description=description,
                faiss_index=faiss_index,
                name=project_name.strip(),
                organization=organization,
                parent_project=parent_project,
                processing=processing,
            )

        return project

    except SQLAlchemyError:
        raise


def get_organization_by_cortico_id(cortico_id: int) -> Organization | None:
    """
    Get an organization by Cortico ID.

    Args:
        cortico_id: The Cortico ID of the organization

    Returns:
        The organization object or None if it doesn't exist
    """
    if not cortico_id:
        return None

    query = select(Organization).where(Organization.cortico_id == cortico_id)
    return db.session.execute(query).scalar_one_or_none()


def get_organization_by_id(organization_id: int) -> Organization | None:
    """
    Get an organization by ID.

    Args:
        organization_id: The ID of the organization

    Returns:
        The organization object or None if it doesn't exist
    """
    if not organization_id:
        return None

    query = select(Organization).where(Organization.id == organization_id)
    return db.session.execute(query).scalar_one_or_none()


def get_organization_by_id_with_projects(organization_id: int) -> Organization | None:
    """
    Get an organization by ID, eager loading projects.

    Args:
        organization_id: The ID of the organization

    Returns:
        The organization object or None if it doesn't exist
    """
    if not organization_id:
        return None

    query = (
        select(Organization)
        .where(Organization.id == organization_id)
        .options(selectinload(Organization.projects))
    )
    return db.session.execute(query).scalar_one_or_none()


def get_organization_by_name(organization_name: str) -> Organization | None:
    """
    Get an organization by name.

    Args:
        organization_name: The name of the organization

    Returns:
        The organization object or None if it doesn't exist
    """
    if not organization_name or not organization_name.strip():
        return None

    query = select(Organization).where(Organization.name == organization_name.strip())
    return db.session.execute(query).scalar_one_or_none()


def get_organizations_by_tool_name(tool_name: str) -> Sequence[Organization]:
    """
    Get organizations by tool name.

    Args:
        tool_name: The name of the tool

    Returns:
        List of organizations (empty list if none found)
    """
    if not tool_name or not tool_name.strip():
        return []

    query = (
        select(Organization)
        .join(Organization.tools)
        .where(Tool.name == tool_name.strip())
    )
    return db.session.execute(query).scalars().all()


def get_project_by_cortico_id(cortico_id: int) -> Project | None:
    """
    Get a project by Cortico ID.

    Args:
        cortico_id: The Cortico ID of the project

    Returns:
        The project object or None if it doesn't exist
    """
    if not cortico_id:
        return None

    query = select(Project).where(Project.cortico_id == cortico_id)
    return db.session.execute(query).scalar_one_or_none()


def get_project_by_id(project_id: int) -> Project | None:
    """
    Get a project by ID.

    Args:
        project_id: The ID of the project

    Returns:
        The project object or None if it doesn't exist
    """
    if not project_id:
        return None

    query = select(Project).where(Project.id == project_id)
    return db.session.execute(query).scalar_one_or_none()


def get_project_by_id_with_conversations(project_id: int) -> Project | None:
    """
    Get a project by ID.

    Args:
        project_id: The ID of the project

    Returns:
        The project object or None if it doesn't exist
    """
    if not project_id:
        return None

    query = (
        select(Project)
        .where(Project.id == project_id)
        .options(selectinload(Project.conversations))
    )
    return db.session.execute(query).scalar_one_or_none()


def get_project_by_name(
    project_name: str, organization_id: int | None = None
) -> Project | None:
    """
    Get a project by name, optionally within a specific organization.

    Args:
        project_name: The name of the project
        organization_id: Optional organization ID to scope the search

    Returns:
        The project object or None if it doesn't exist
    """
    if not project_name or not project_name.strip():
        return None
    if organization_id:
        query = (
            select(Project)
            .where(Project.name == project_name.strip())
            .where(Project.organization_id == organization_id)
        )
    else:
        query = select(Project).where(Project.name == project_name.strip())
    try:
        return db.session.execute(query).scalar_one_or_none()
    except MultipleResultsFound:
        logger.warning(f"Multiple projects found with name '{project_name}', ignoring")
        return None


def get_project_by_resource_type_and_cortico_id(
    cortico_resource_type: str, project_cortico_id: int
) -> Project | None:
    """
    Get a project by resource type and name.
    Useful when searching for a corpus project by the name of the collection project.

    Args:
        cortico_resource_type: The type of Cortico resource
        project_cortico_id: The Cortico ID of the project

    Returns:
        The project object or None if it doesn't exist
    """
    if not project_cortico_id:
        return None
    if not cortico_resource_type or not cortico_resource_type.strip():
        return None

    query = (
        select(Project)
        .where(Project.cortico_id == project_cortico_id)
        .where(Project.cortico_resource_type == cortico_resource_type.strip())
    )
    return db.session.execute(query).scalar_one_or_none()


def get_project_by_resource_type_and_name(
    cortico_resource_type: str, project_name: str
) -> Project | None:
    """
    Get a project by resource type and name.
    Useful when running a search in Forage.

    Args:
        cortico_resource_type: The type of Cortico resource
        project_name: The name of the project

    Returns:
        The project object or None if it doesn't exist
    """
    if not project_name:
        return None
    if not cortico_resource_type or not cortico_resource_type.strip():
        return None

    query = (
        select(Project)
        .where(Project.name == project_name.strip())
        .where(Project.cortico_resource_type == cortico_resource_type.strip())
    )
    try:
        return db.session.execute(query).scalar_one_or_none()
    except MultipleResultsFound:
        logger.warning(
            f"Multiple projects found with name '{project_name}' and"
            f" resource type '{cortico_resource_type}', returning first"
        )
        return db.session.execute(query.limit(1)).scalar_one_or_none()


def get_projects_by_cortico_id(cortico_id: int) -> Sequence[Project]:
    """
    Get all projects by Cortico ID.

    Args:
        cortico_id: The Cortico ID of the projects

    Returns:
        List of projects (empty list if none found)
    """

    if not cortico_id:
        return []

    query = select(Project).where(Project.cortico_id == cortico_id)
    return db.session.execute(query).scalars().all()


def get_projects_by_organization_id(organization_id: int) -> Sequence[Project]:
    """
    Get all projects for an organization by ID.

    Args:
        organization_id: The ID of the organization

    Returns:
        List of projects (empty list if none found)
    """
    if not organization_id:
        return []

    query = select(Project).where(Project.organization_id == organization_id)
    return db.session.execute(query).scalars().all()


def get_projects_by_organization_id_with_conversations(
    organization_id: int,
) -> Sequence[Project]:
    """
    Get all projects for an organization by ID, eager loading conversations.

    Args:
        organization_id: The ID of the organization

    Returns:
        List of projects (empty list if none found)
    """
    if not organization_id:
        return []

    query = (
        select(Project)
        .where(Project.organization_id == organization_id)
        .options(selectinload(Project.conversations))
    )
    return db.session.execute(query).scalars().all()


def update_organization(
    organization: Organization,
    commit: bool = True,
    cortico_id: int | None = None,
    description: str | None = None,
    name: str | None = None,
    projects: list[Project] | None = None,
) -> None:
    """
    Update an organization's details.

    Args:
        organization: The organization to update
        commit: Whether to commit the transaction (default: True)
        cortico_id: Optional new Cortico ID
        description: Optional new description
        name: Optional new name
        projects: Optional new projects

    Raises:
        ValueError: If organization is missing
        SQLAlchemyError: If database operation fails
    """

    updated = False

    if name is not None and name.strip() and organization.name != name.strip():
        organization.name = name.strip()
        updated = True

    if cortico_id is not None and organization.cortico_id != cortico_id:
        organization.cortico_id = cortico_id
        updated = True

    if description is not None and organization.description != description.strip():
        organization.description = description.strip() if description.strip() else None
        updated = True

    if projects is not None and projects != organization.projects:
        organization.projects = projects
        updated = True

    if updated:
        with managed_commit(commit):
            db.session.add(organization)


def update_project(
    project: Project,
    accounts: list[Account] | None = None,
    commit: bool = True,
    context_window: int | None = None,
    conversations: list[Conversation] | None = None,
    cortico_resource_id: int | None = None,
    cortico_resource_type: str | None = None,
    description: str | None = None,
    faiss_index: bytes | None = None,
    name: str | None = None,
    organization: Organization | None = None,
    parent_project: Project | None = None,
    processing: bool | None = None,
) -> None:
    """
    Update project details.

    Args:
        project: The project to update
        accounts: Optional new accounts
        commit: Whether to commit the transaction (default: True)
        context_window: Optional new context window
        conversations: Optional new conversations
        cortico_resource_id: Optional new resource ID
        cortico_resource_type: Optional new resource type
        description: Optional new description
        faiss_index: Optional new FAISS index
        name: Optional new name
        organization: Optional new organization
        parent_project: Optional new parent project
        processing: Optional new processing status

    Raises:
        ValueError: If project is missing
        SQLAlchemyError: If database operation fails
    """
    updated = False

    if organization is not None and project.organization_id != organization.id:
        project.organization = organization
        updated = True

    if accounts:
        new_accounts = set(accounts) - set(project.accounts)
        if new_accounts:
            project.accounts.extend(new_accounts)
            updated = True

    if name is not None and name.strip() and project.name != name.strip():
        project.name = name.strip()
        updated = True

    if description is not None:
        new_description = description.strip() if description.strip() else None
        if project.description != new_description:
            project.description = new_description
            updated = True

    if (
        cortico_resource_type is not None
        and cortico_resource_type.strip()
        and project.cortico_resource_type != cortico_resource_type.strip()
    ):
        project.cortico_resource_type = cortico_resource_type.strip()
        updated = True

    if cortico_resource_id is not None and project.cortico_id != cortico_resource_id:
        project.cortico_id = cortico_resource_id
        updated = True

    if conversations:
        new_conversations = set(conversations) - set(project.conversations)
        if new_conversations:
            project.conversations.extend(new_conversations)
            updated = True

    if faiss_index is not None and project.faiss_index != faiss_index:
        project.faiss_index = faiss_index
        updated = True

    if processing is not None and project.processing != processing:
        project.processing = processing
        updated = True

    if context_window is not None and project.context_window != context_window:
        project.context_window = context_window
        updated = True

    if parent_project is not None and project.parent_project_id != parent_project.id:
        project.parent_project = parent_project
        updated = True

    if updated:
        with managed_commit(commit):
            db.session.add(project)
