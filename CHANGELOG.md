# Changelog

## [Unreleased]

### Critical fixes
- Fixed shared cleanup manager wiring so lifecycle startup and route handlers reference the same runtime instance.
- Fixed frontend API contract mismatches:
  - Corrected file content fetch to use `GET /files/{upload_id}/content?path=...`.
  - Corrected summary fetch calls to use `GET /summary/{upload_id}`.
  - Normalized source field handling in chat UI (`filepath` vs `file` key).
- Fixed `MetadataBuilder` directory scanning to use `os.walk` instead of `Path.walk`, restoring compatibility with Python 3.10/3.11.
- Corrected corrupted UI labels containing replacement characters.

### Dependency upgrades
- Upgraded core dependencies in `requirements.txt` and companion requirement files to current stable releases (FastAPI, Uvicorn, Pydantic, Streamlit, HTTPX, pytest, and related tooling).
- Pinned `google-generativeai` and aligned AI dependency versions for more reproducible installs.
- Migrated Pydantic/FastAPI compatibility points:
  - Replaced deprecated `regex=` in `Query(...)` with `pattern=`.
  - Replaced `.dict()` with `.model_dump()` for model serialization.
  - Replaced `class Config` settings pattern with `SettingsConfigDict`.
- Fixed mutable default model field in `FileSummary.parse_errors` using `Field(default_factory=list)`.

### Architecture improvements
- Replaced ad-hoc list-based rate limiting with a bounded, lock-protected deque implementation and proxy-aware client IP normalization (`X-Forwarded-For` support).
- Standardized upload path resolution in graph/comparison routes to use configured absolute paths from `settings` instead of hardcoded relative `uploads/` paths.
- Added bounded in-memory cache helpers for dependency graph and metadata caches to prevent unbounded growth in long-running processes.

### Missing functionality
- Replaced placeholder Q&A endpoint with a working retrieval flow over persisted summaries:
  - Keyword-based source ranking and evidence extraction.
  - Template-mode fallback answers when AI is unavailable.
  - Gemini-backed answer generation when configured.
- Added retry logic with exponential backoff for Gemini query generation to reduce transient failure impact.
- Strengthened query request validation (`question` length bounds and `max_results` bounds).
- Hardened ZIP upload validation and extraction path checks using normalized destination path validation.

### Testing
- Added `tests/test_api_endpoints.py` with integration-style API coverage using `TestClient`.
- New tests verify end-to-end behavior for:
  - Health checks
  - Upload -> file listing/content -> summarization -> query flow
  - Dependency graph generation and codebase comparison endpoints
- Tests isolate filesystem state via temporary upload/summary directories and disable AI/cleanup side effects for deterministic runs.

### Documentation
- Rewrote `README.md` for accurate, from-scratch setup and execution:
  - Updated dependency install paths (full vs minimal)
  - Clarified environment configuration for demo vs AI mode
  - Documented current endpoint surface and URLs
  - Added test execution instructions and runtime behavior notes
