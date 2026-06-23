"""API endpoints for the Forage application."""

from flask import Blueprint, Response, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from flask_security import auth_required, current_user, roles_required

from app.blueprints.auth.routes import cortico_logout
from app.celery import celery_app
from app.configurations.forage import ForageConfig
from app.dbutils.projects import get_forage_corpus_projects, get_project_by_name
from app.errors import SessionExpiredError
from app.models import Project
from app.services.authorization import verify_jwt_token_and_get_user
from app.services.common import capture_email
from app.services.forage import get_corpora_stats
from app.services.forage_processing_tasks import (
    sync_and_process_corpus,
    sync_public_conversations,
)
from app.services.forage_search_tasks import run_forage_analysis, run_forage_search
from app.utils.common import CORPUS_RESOURCE_TYPE, convert_results_to_csv, mask_email

forage_bp = Blueprint("forage", __name__)


@forage_bp.route("/analyze", methods=["POST"])
def analyze() -> tuple[Response, int]:
    """
    Start an analysis task and return task ID for polling.
    """
    try:
        request_data = request.get_json()
        user_input = request_data.get("userInput", "")
        results = request_data.get("results", [])
        model = request_data.get("model", "gpt-4o")
        input_scope = request_data.get("inputScope", ForageConfig.DEFAULT_INPUT_SCOPE)
        log_id = request_data.get("logId")
        # Verify data
        if not user_input.strip():
            return jsonify({"error": "User input is required"}), 400
        if not results:
            return jsonify({"error": "No results to analyze"}), 400

        # Start async task
        task = run_forage_analysis.delay(
            input_scope=input_scope,
            model=model,
            results=results,
            user_input=user_input,
            log_id=log_id,
        )

        return jsonify(
            {"task_id": task.id, "status": "processing", "message": "Analysis started"}
        ), 202

    except Exception:
        current_app.logger.error("Analysis endpoint failed", exc_info=True)
        return jsonify({"error": "Analysis failed"}), 500


@forage_bp.route("/capture-email", methods=["POST"])
def capture_email_forage() -> tuple[Response, int]:
    """
    Capture an email from Forage.
    """
    data = request.get_json()
    email = data.get("email")
    if not email:
        return jsonify({"error": "Email required"}), 400

    tool_name = "forage"
    try:
        success = capture_email(email, tool_name)
        if not success:
            current_app.logger.error(
                f"Failed to save Forage email: {mask_email(email)}"
            )
            return jsonify({"error": "Failed to capture email"}), 500
        return jsonify({"message": "Email captured successfully"}), 200
    except Exception:
        current_app.logger.error("Email capture failed", exc_info=True)
        return jsonify({"error": "Failed to capture email"}), 500


@forage_bp.route("/download-csv", methods=["POST"])
def download_csv() -> tuple[Response, int]:
    """
    Download search results as CSV.
    """
    try:
        request_data = request.get_json()
        results = request_data.get("results", [])
        if not results:
            return jsonify({"error": "No results to download"}), 400

        # Convert results to CSV using the existing utility function
        csv_bytes = convert_results_to_csv(results)

        # Convert bytes to string for JSON response
        csv_data = csv_bytes.decode("utf-8")

        return jsonify({"csvData": csv_data}), 200

    except Exception:
        current_app.logger.error("CSV download failed", exc_info=True)
        return jsonify({"error": "Failed to generate CSV"}), 500


@forage_bp.route("/corpora", methods=["GET"])
def get_corpora() -> tuple[Response, int]:
    """
    Get data for all accessible corpora.

    Returns:
        JSON response with corpus data if successful, otherwise error message
            - name
            - description
            - conversationCount
            - conversations
            - earliestConversation
            - latestConversation
            - available
    """
    authenticated_user = verify_jwt_token_and_get_user(optional=True)

    public_corpus = None
    user_corpora: list[Project] = []

    # Get public corpus
    try:
        public_corpus = get_project_by_name(ForageConfig.PUBLIC_CORPUS_NAME) or None
    except Exception as e:
        current_app.logger.error(
            f"Error loading public conversations: {str(e)}", exc_info=True
        )

    # Get user corpora
    if authenticated_user:
        try:
            user_corpora = [
                project
                for project in authenticated_user.projects
                if project.cortico_resource_type == CORPUS_RESOURCE_TYPE
                and project.name != ForageConfig.PUBLIC_CORPUS_NAME
            ]
        except Exception as e:
            current_app.logger.error(
                f"Error loading user conversations: {str(e)}", exc_info=True
            )

    # Gather all project IDs and fetch stats in a single query
    all_projects = []
    if public_corpus:
        all_projects.append(("public", public_corpus))
    for p in user_corpora:
        all_projects.append((str(p.id), p))

    project_ids = [p[1].id for p in all_projects]
    stats = get_corpora_stats(project_ids)

    corpus_data = {}
    for key, project in all_projects:
        s = stats.get(project.id, {})
        corpus_data[key] = {
            "name": project.name,
            "description": project.description or "",
            "conversationCount": s.get("conversationCount", 0),
            "earliestConversation": s.get("earliestConversation", "N/A"),
            "latestConversation": s.get("latestConversation", "N/A"),
            "available": project.faiss_index is not None and not project.processing,
        }

    return jsonify({"corpora": corpus_data}), 200


@forage_bp.route("/sync_public_conversations", methods=["GET"])
@auth_required()
@roles_required("admin", "super_admin")
def sync_public_conversations_route() -> tuple[Response, int]:
    """
    Sync the public Cortico conversations for Forage. Used mainly in the admin portal.

    Returns:
        A JSON response with the message "Public Cortico conversations synced"
        if successful, otherwise an error message
    """
    try:
        user_tokens = current_app.token_storage.get_tokens(current_user.id)
        has_valid_tokens = (
            user_tokens
            and "accessToken" in user_tokens
            and "refreshToken" in user_tokens
        )
        if not has_valid_tokens:
            return jsonify({"error": "Invalid user tokens"}), 401
        sync_public_conversations.delay(user_id=current_user.id)
        return jsonify({"message": "Public Cortico conversations syncing"}), 200
    except SessionExpiredError:
        return cortico_logout()
    except Exception:
        current_app.logger.error("Failed to sync public conversations", exc_info=True)
        return jsonify({"error": "Failed to sync public conversations"}), 500


@forage_bp.route("/resync_all_corpora", methods=["GET"])
@auth_required()
@roles_required("admin", "super_admin")
def resync_all_corpora() -> tuple[Response, int]:
    """
    Resync all Forage corpora using the current user's Cortico tokens.
    """
    try:
        user_tokens = current_app.token_storage.get_tokens(current_user.id)
        has_valid_tokens = (
            user_tokens
            and "accessToken" in user_tokens
            and "refreshToken" in user_tokens
        )
        if not has_valid_tokens:
            return jsonify(
                {"error": "No valid Cortico tokens. Log in to Cortico first."}
            ), 401

        for project in get_forage_corpus_projects():
            sync_and_process_corpus.delay(project.id, current_user.id)
        return jsonify({"message": "Corpora resynced"}), 200
    except Exception:
        current_app.logger.error("resync_all_corpora failed", exc_info=True)
        return jsonify({"error": "Failed to resync corpora"}), 500


@forage_bp.route("/search", methods=["POST"])
def search() -> tuple[Response, int]:
    """
    Start a search task and return task ID for polling.
    """
    # Check authentication
    verify_jwt_in_request(optional=True)
    user_id = get_jwt_identity()

    request_data = request.get_json()
    if request_data is None:
        return jsonify({"error": "No search data provided"}), 400

    # Extract request parameters
    corpora = request_data.get("corpora", [])
    subject = request_data.get("subject", "")
    objective = request_data.get("objective", "")
    custom_objective = request_data.get("customObjective", "")
    input_scope = request_data.get("inputScope", ForageConfig.DEFAULT_INPUT_SCOPE)
    date_range = request_data.get("dateRange")
    restrict_to_highlights = request_data.get("restrictToHighlights", False)

    # Validate
    if not subject.strip() and not objective.strip() and not custom_objective.strip():
        return jsonify({"error": ForageConfig.SUBJECT_REQUIRED_ERROR}), 400

    # Start async task
    task = run_forage_search.delay(
        corpora=corpora,
        input_scope=input_scope,
        subject=subject or custom_objective,
        authenticated_user_id=user_id,
        date_range=date_range,
        restrict_to_highlights=restrict_to_highlights,
        objective=objective,
    )

    return jsonify(
        {"task_id": task.id, "status": "processing", "message": "Search started"}
    ), 202


@forage_bp.route("/task/<task_id>", methods=["GET"])
def get_task_status(task_id: str) -> tuple[Response, int]:
    """
    Get the status of a background task.

    Returns: a JSON response with the status of the task
        - task_id
        - state
        - status
        - result (if successful)
        - error (if failed)
    """
    status_map = {
        "PENDING": "pending",
        "STARTED": "processing",
        "RETRY": "processing",
        "SUCCESS": "completed",
        "FAILURE": "failed",
    }
    task = celery_app.AsyncResult(task_id)
    response = {
        "task_id": task_id,
        "state": task.state,
        "status": status_map.get(task.state, "unknown"),
    }

    if task.state == "SUCCESS":
        response["result"] = task.result
    elif task.state == "FAILURE":
        response["error"] = str(task.info)

    return jsonify(response), 200
