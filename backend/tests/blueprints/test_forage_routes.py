"""Tests for app.blueprints.forage.routes."""

from unittest.mock import MagicMock, patch

from flask.testing import FlaskClient


def _post(client: FlaskClient, url: str, json: dict) -> tuple:
    """
    Post a request to the given URL.

    Args:
        client (FlaskClient): the Flask client
        url (str): the URL to post to
        json (dict): the JSON data to send

    Returns:
        tuple: the response and response JSON
    """
    resp = client.post(url, json=json)
    return resp, resp.get_json()


class TestSearch:
    """Test the Forage search functionality."""

    _URL = "/api/forage/search"

    def test_empty_subject_returns_400(self, client: FlaskClient) -> None:
        """No subject should return error."""
        resp, data = _post(client, self._URL, {"subject": "", "corpora": []})
        assert resp.status_code == 400
        assert "error" in data

    def test_no_json_body_returns_4xx(self, client: FlaskClient) -> None:
        """Missing Content-Type / body is rejected with a 4xx error."""
        resp = client.post(self._URL)
        assert 400 <= resp.status_code < 500

    def test_valid_request_returns_202_and_task_id(self, client: FlaskClient) -> None:
        """Valid request should succeed and return task ID for polling."""
        fake_task = MagicMock()
        fake_task.id = "fake-task-id"
        with patch(
            "app.blueprints.forage.routes.run_forage_search.delay",
            return_value=fake_task,
        ):
            resp, data = _post(
                client,
                self._URL,
                {"subject": "community health", "corpora": ["public"]},
            )
        assert resp.status_code == 202
        assert data["task_id"] == "fake-task-id"
        assert data["status"] == "processing"

    def test_custom_objective_counts_as_subject(self, client: FlaskClient) -> None:
        """A non-empty customObjective satisfies the subject-required validation."""
        fake_task = MagicMock()
        fake_task.id = "fake-task-id"
        with patch(
            "app.blueprints.forage.routes.run_forage_search.delay",
            return_value=fake_task,
        ):
            resp, _ = _post(
                client,
                self._URL,
                {"subject": "", "customObjective": "custom prompt", "corpora": []},
            )
        assert resp.status_code == 202


class TestAnalyze:
    """Test the Forage search functionality."""

    _URL = "/api/forage/analyze"

    def test_empty_user_input_returns_400(self, client: FlaskClient) -> None:
        """No user should error."""
        resp, data = _post(
            client, self._URL, {"userInput": "   ", "results": [{"x": 1}]}
        )
        assert resp.status_code == 400
        assert "error" in data

    def test_no_results_returns_400(self, client: FlaskClient) -> None:
        """No results should error."""
        resp, data = _post(client, self._URL, {"userInput": "summarize", "results": []})
        assert resp.status_code == 400
        assert "error" in data

    def test_valid_request_returns_202_and_task_id(self, client: FlaskClient) -> None:
        """Valid request should succeed and return task ID for polling."""
        fake_task = MagicMock()
        fake_task.id = "analysis-task-id"
        with patch(
            "app.blueprints.forage.routes.run_forage_analysis.delay",
            return_value=fake_task,
        ):
            resp, data = _post(
                client,
                self._URL,
                {
                    "userInput": "What are the themes?",
                    "results": [{"res_idx": 1, "content": "text"}],
                },
            )
        assert resp.status_code == 202
        assert data["task_id"] == "analysis-task-id"
        assert data["status"] == "processing"


class TestDownloadCsv:
    """Test ability to download Forage results as CSV."""

    _URL = "/api/forage/download-csv"

    def test_no_results_returns_400(self, client: FlaskClient) -> None:
        """No results should error."""
        resp, data = _post(client, self._URL, {"results": []})
        assert resp.status_code == 400
        assert "error" in data

    def test_valid_results_returns_csv_string(self, client: FlaskClient) -> None:
        """Valid results should succeed."""
        resp, data = _post(
            client,
            self._URL,
            {"results": [{"speaker": "Alice", "content": "Hello world"}]},
        )
        assert resp.status_code == 200
        assert "csvData" in data
        assert "Alice" in data["csvData"]


class TestGetTaskStatus:
    """Test ability to get Forage task status for polling."""

    def _task(self, state: str, result=None, info=None) -> MagicMock:
        """
        Create a mock task.

        Args:
            state (str): the state of the task (e.g. 'PENDING')
            result (_type_, optional): the result data. Defaults to None.
            info (_type_, optional): additional information. Defaults to None.

        Returns:
            MagicMock: the mock task.
        """
        t = MagicMock()
        t.state = state
        t.result = result
        t.info = info
        return t

    def test_pending_state(self, client: FlaskClient) -> None:
        """Task should immediately return pending status."""
        with patch(
            "app.blueprints.forage.routes.celery_app.AsyncResult",
            return_value=self._task("PENDING"),
        ):
            resp = client.get("/api/forage/task/abc123")
        data = resp.get_json()
        assert resp.status_code == 200
        assert data["state"] == "PENDING"
        assert data["status"] == "pending"

    def test_success_state_includes_result(self, client: FlaskClient) -> None:
        """Successful task should return results."""
        with patch(
            "app.blueprints.forage.routes.celery_app.AsyncResult",
            return_value=self._task("SUCCESS", result={"results": []}),
        ):
            resp = client.get("/api/forage/task/abc123")
        data = resp.get_json()
        assert data["status"] == "completed"
        assert "result" in data

    def test_failure_state_includes_error(self, client: FlaskClient) -> None:
        """Failure should include error message."""
        with patch(
            "app.blueprints.forage.routes.celery_app.AsyncResult",
            return_value=self._task("FAILURE", info=Exception("timeout")),
        ):
            resp = client.get("/api/forage/task/abc123")
        data = resp.get_json()
        assert data["status"] == "failed"
        assert "error" in data

    def test_retry_maps_to_processing(self, client: FlaskClient) -> None:
        """Retry should return processing status."""
        with patch(
            "app.blueprints.forage.routes.celery_app.AsyncResult",
            return_value=self._task("RETRY"),
        ):
            resp = client.get("/api/forage/task/abc123")
        assert resp.get_json()["status"] == "processing"


class TestGetCorpora:
    """Test ability to get corpora."""

    def test_returns_empty_corpora_when_no_public_corpus(
        self, client: FlaskClient
    ) -> None:
        """When get_project_by_name returns None, corpora dict is empty."""
        with (
            patch(
                "app.blueprints.forage.routes.get_project_by_name", return_value=None
            ),
            patch(
                "app.blueprints.forage.routes.verify_jwt_token_and_get_user",
                return_value=None,
            ),
        ):
            resp = client.get("/api/forage/corpora")
        assert resp.status_code == 200
        assert resp.get_json()["corpora"] == {}

    def test_returns_public_corpus_data(self, client: FlaskClient) -> None:
        """When a public corpus exists it appears in the corpora dict."""
        mock_corpus = MagicMock()
        mock_corpus.name = "Public Cortico Conversations"
        mock_corpus.description = "Public data"
        mock_corpus.faiss_index = b"fake"
        mock_corpus.processing = False

        with (
            patch(
                "app.blueprints.forage.routes.get_project_by_name",
                return_value=mock_corpus,
            ),
            patch(
                "app.blueprints.forage.routes.verify_jwt_token_and_get_user",
                return_value=None,
            ),
            patch(
                "app.blueprints.forage.routes.get_corpora_stats",
                return_value={
                    mock_corpus.id: {
                        "conversationCount": 0,
                        "earliestConversation": "N/A",
                        "latestConversation": "N/A",
                    },
                },
            ),
        ):
            resp = client.get("/api/forage/corpora")
        data = resp.get_json()
        assert resp.status_code == 200
        assert "public" in data["corpora"]


class TestFormatCorpusData:
    """Tests the internal helper via the /corpora endpoint."""

    def _mock_corpus(self, faiss_index: bytes | None, processing: bool) -> MagicMock:
        """
        Create a mock corpus.

        Args:
            faiss_index (bytes | None): the FAISS index for the corpus
            processing (bool): whether the corpus is processing or not

        Returns:
            MagicMock: _description_
        """
        c = MagicMock()
        c.name = "Test Corpus"
        c.description = "desc"
        c.faiss_index = faiss_index
        c.processing = processing
        return c

    def _get_corpus_data(self, client: FlaskClient, corpus: MagicMock) -> dict:
        """
        Get data for the corpus.

        Args:
            client (FlaskClient): the Flask client
            corpus (MagicMock): the corpus object

        Returns:
            dict: the results of the API request
        """
        with (
            patch(
                "app.blueprints.forage.routes.get_project_by_name",
                return_value=corpus,
            ),
            patch(
                "app.blueprints.forage.routes.verify_jwt_token_and_get_user",
                return_value=None,
            ),
            patch(
                "app.blueprints.forage.routes.get_corpora_stats",
                return_value={
                    corpus.id: {
                        "conversationCount": 0,
                        "earliestConversation": "N/A",
                        "latestConversation": "N/A",
                    },
                },
            ),
        ):
            return client.get("/api/forage/corpora").get_json()["corpora"]["public"]

    def test_available_when_indexed_and_not_processing(
        self, client: FlaskClient
    ) -> None:
        """Should be available if not processing and FAISS index exists."""
        corpus = self._mock_corpus(faiss_index=b"data", processing=False)
        assert self._get_corpus_data(client, corpus)["available"] is True

    def test_not_available_when_no_faiss_index(self, client: FlaskClient) -> None:
        """Should not be available if no FAISS index exists."""
        corpus = self._mock_corpus(faiss_index=None, processing=False)
        assert self._get_corpus_data(client, corpus)["available"] is False

    def test_not_available_when_processing(self, client: FlaskClient) -> None:
        """Should not be available if processing."""
        corpus = self._mock_corpus(faiss_index=b"data", processing=True)
        assert self._get_corpus_data(client, corpus)["available"] is False
