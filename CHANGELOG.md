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
