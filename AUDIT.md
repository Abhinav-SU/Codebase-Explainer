# AUDIT: Codebase Explainer

## Purpose
This project provides a FastAPI backend plus Streamlit frontend to upload zipped codebases, extract and parse source files, generate template/AI summaries, visualize dependencies, and compare multiple uploads. It is intended as a developer aid for understanding unfamiliar repositories quickly.

## Architecture and Flow
1. `streamlit_app.py` uploads a ZIP to `POST /upload`.
2. `app/routes/upload.py` validates, stores temp ZIP, extracts to `uploads/{upload_id}`.
3. `POST /summary/{upload_id}` in `app/routes/summary.py` AST-parses Python files and optionally calls Gemini for AI summaries, then persists to `summaries/{upload_id}/file_summaries.json`.
4. `GET /files/{upload_id}` and `GET /files/{upload_id}/content` list and read parsed files.
5. `GET /api/graph/{upload_id}` computes dependency graph from imports.
6. `GET/POST /api/comparison/*` builds metadata and compares uploaded codebases.
7. `app/main.py` wires middleware, lifecycle startup, cleanup scheduling, and routes.

## Dependency Audit
- **FastAPI stack is old**: `fastapi==0.109.0`, `uvicorn==0.27.0`, `python-multipart==0.0.6`, `python-json-logger==2.0.7` are behind current stable versions.
- **Gemini package unpinned upper range** (`google-generativeai>=0.8.0`) risks drift and breaking updates.
- **Pydantic usage mixed**: mostly v2-compatible, but contains v1-style API usage (`Query(..., regex=...)` and `.dict()`).
- **No lock file / reproducible env strategy** for stable installs.
- **Docker healthcheck depends on `curl`**, but image does not install it.

## API/Functionality Review
- **Broken frontend file-content call**: UI calls `GET /files/{upload_id}/{relative_path}`, but backend exposes `GET /files/{upload_id}/content?path=...`; file content view fails.
- **Incorrect summary fetch call in UI**: UI does `GET /summary/{upload_id}?mode=hybrid`; GET endpoint does not accept `mode`.
- **Q&A endpoint is placeholder** despite being presented as a feature; returns static response and no retrieval.
- **Upload validation trusts filename extension and seeks over file object** without robust MIME/content checks before full read.
- **In-memory caches in routes** (`_graph_cache`, `_metadata_cache`) can grow unbounded and are not process-safe under multi-worker deployment.
- **Cleanup manager split-brain risk**: `main.py` and `utils.cleanup` maintain separate globals; health/delete routes may see stale `None`.
- **Rate limiting uses naive in-memory per-IP list**, no eviction cap, no proxy awareness, not safe across workers.
- **MetadataBuilder uses `Path.walk()`**, unavailable in Python 3.11 and earlier; project claims Python 3.10+, so metadata/comparison path will crash on typical supported environments.

## Security Review
- **No authentication/authorization** on upload/list/content/query/delete endpoints.
- **CORS configuration allows credentials with broad origin list**, risky if misconfigured in production.
- **ZIP path traversal checks are simplistic** (`'..' in member`), can false-positive and still miss some normalization edge cases.
- **No upload malware/content scanning** (expected for production but absent).
- **Potential information disclosure**: generic exception handler includes request path and exception type; acceptable for dev, should be hardened for prod.

## Performance Review
- **Blocking file IO in async routes** (`open`, `os.walk`, AST parsing) can block event loop under load.
- **Per-request filesystem scans** (e.g., list files) are repeated and uncached at file level.
- **No bounded pagination metadata strategy** for very large projects (everything gathered then sliced).
- **Cleanup scheduler uses `schedule` with thread polling**; acceptable for small workloads, limited observability/reliability at scale.

## Outdated Patterns (2025/2026)
- Pydantic v2 migration incomplete (`regex` in Query and `.dict()` serialization).
- FastAPI + middleware stack should move to maintained versions and better structured lifespan/shared state.
- Ad-hoc global mutable module variables for app services should be replaced with app state dependencies.
- Docker build should run as non-root and include explicit runtime dependencies for health checks.

## Missing Functionality
- Real Q&A retrieval pipeline (indexing + semantic retrieval + grounded response).
- Proper automated test suite (currently no endpoint/service tests).
- Production-grade rate limiting backend (Redis) or at least deterministic in-memory limiter with bounded memory.
- Clear startup checks + consistency between backend runtime config and frontend endpoint usage.
- Robust user-facing docs that match actual endpoints and setup flow.

## Prioritized Upgrade Plan
1. **Critical fixes**: repair broken frontend/backend contracts, Python compatibility bug, lifecycle/shared-state issues.
2. **Dependency upgrades**: bring framework/util dependencies to current stable versions and fix API migrations.
3. **Architecture improvements**: centralize app state/services, tighten config and middleware behavior.
4. **Missing functionality**: implement meaningful non-placeholder Q&A fallback/retrieval and stronger error responses.
5. **Testing**: add API tests for upload/files/summary/health/comparison critical paths.
6. **Documentation**: rewrite README to match real setup/run/feature status and upgrade changelog.
