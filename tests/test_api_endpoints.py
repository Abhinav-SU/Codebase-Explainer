import io
import zipfile

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app


def _build_zip(files: dict[str, str]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as zip_ref:
        for filepath, content in files.items():
            zip_ref.writestr(filepath, content)
    return buffer.getvalue()


@pytest.fixture()
def client():
    original_cleanup_enabled = settings.cleanup_enabled
    original_enable_ai = settings.enable_ai_features
    original_gemini_key = settings.gemini_api_key

    settings.cleanup_enabled = False
    settings.enable_ai_features = False
    settings.gemini_api_key = None
    settings.ensure_directories_exist()

    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        settings.cleanup_enabled = original_cleanup_enabled
        settings.enable_ai_features = original_enable_ai
        settings.gemini_api_key = original_gemini_key


def _upload_codebase(test_client: TestClient, files: dict[str, str]) -> str:
    zip_bytes = _build_zip(files)
    response = test_client.post(
        "/upload",
        files={"file": ("codebase.zip", zip_bytes, "application/zip")},
    )
    assert response.status_code == 201, response.text
    return response.json()["upload_id"]


def test_health_endpoint(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "healthy"
    assert "timestamp" in payload
    assert payload["ai_available"] is False


def test_upload_files_summary_and_query_flow(client: TestClient):
    upload_id = _upload_codebase(
        client,
        {
            "app/main.py": "import os\n\ndef run():\n    return os.getcwd()\n",
            "app/helpers.py": "class Helper:\n    pass\n",
        },
    )

    files_response = client.get(f"/files/{upload_id}")
    assert files_response.status_code == 200
    files_payload = files_response.json()
    assert files_payload["total_files"] == 2

    content_response = client.get(
        f"/files/{upload_id}/content",
        params={"path": "app/main.py"},
    )
    assert content_response.status_code == 200
    assert "def run()" in content_response.json()["content"]

    summary_response = client.post(f"/summary/{upload_id}", params={"mode": "template"})
    assert summary_response.status_code == 200
    summary_payload = summary_response.json()
    assert summary_payload["total_files"] == 2
    assert summary_payload["successfully_summarized"] >= 1

    query_response = client.post(
        f"/query/{upload_id}",
        json={"question": "Where is run defined?", "max_results": 3},
    )
    assert query_response.status_code == 200
    query_payload = query_response.json()
    assert query_payload["mode"] in {"template_only", "template_fallback"}
    assert len(query_payload["sources"]) >= 1
    assert "run" in query_payload["answer"].lower()


def test_graph_and_comparison_endpoints(client: TestClient):
    base_upload_id = _upload_codebase(
        client,
        {
            "pkg/a.py": "from pkg.b import value\n",
            "pkg/b.py": "value = 1\n",
        },
    )
    compare_upload_id = _upload_codebase(
        client,
        {
            "pkg/a.py": "from pkg.b import value\nfrom pkg.c import fn\n",
            "pkg/b.py": "value = 2\n",
            "pkg/c.py": "def fn():\n    return 42\n",
        },
    )

    graph_response = client.get(f"/api/graph/{base_upload_id}")
    assert graph_response.status_code == 200
    graph_payload = graph_response.json()
    assert "nodes" in graph_payload
    assert "edges" in graph_payload

    metadata_response = client.get(f"/api/comparison/metadata/{base_upload_id}")
    assert metadata_response.status_code == 200
    assert metadata_response.json()["upload_id"] == base_upload_id

    compare_response = client.post(
        "/api/comparison/compare",
        params={
            "base_upload_id": base_upload_id,
            "compare_upload_id": compare_upload_id,
        },
    )
    assert compare_response.status_code == 200
    compare_payload = compare_response.json()
    assert compare_payload["base_upload_id"] == base_upload_id
    assert compare_payload["compare_upload_id"] == compare_upload_id
    assert "pkg/c.py" in compare_payload["files_added"]
