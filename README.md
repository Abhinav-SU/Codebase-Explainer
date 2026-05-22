# Codebase Explainer

Codebase Explainer is a FastAPI + Streamlit application that helps you inspect uploaded repositories by:
- parsing source files,
- generating structural summaries,
- answering questions from generated summaries,
- visualizing Python import dependencies,
- comparing two uploaded codebases.

## Stack
- Backend: FastAPI
- Frontend: Streamlit
- Parsing: Python AST
- Optional AI: Google Gemini (`google-generativeai`)

## Project Layout
```text
app/
  main.py
  config.py
  routes/
  services/
  models/
utils/
streamlit_app.py
tests/
requirements*.txt
```

## Prerequisites
- Python 3.10+
- `pip`
- Optional: Gemini API key for AI-backed answers/summaries

## 1) Clone and install
```powershell
git clone <your-repo-url>
cd Codebase-Explainer

python -m venv .venv
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
```

For no-AI local demo:
```powershell
pip install -r requirements-minimal.txt
```

## 2) Configure environment
```powershell
copy .env.example .env
```

Recommended demo config in `.env`:
```env
ENABLE_AI_FEATURES=false
DEMO_MODE=true
```

To enable AI:
```env
ENABLE_AI_FEATURES=true
GEMINI_API_KEY=your_real_key
```

## 3) Run backend
```powershell
uvicorn app.main:app --reload
```

Backend URLs:
- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 4) Run frontend
In a second terminal:
```powershell
.\.venv\Scripts\Activate.ps1
streamlit run streamlit_app.py
```

Frontend URL:
- `http://localhost:8501`

## Core API Endpoints
- `GET /health`
- `GET /health/ready`
- `POST /upload`
- `DELETE /upload/{upload_id}`
- `GET /files/{upload_id}`
- `GET /files/{upload_id}/content?path=...`
- `POST /summary/{upload_id}`
- `GET /summary/{upload_id}`
- `POST /query/{upload_id}`
- `GET /api/graph/{upload_id}`
- `GET /api/comparison/list`
- `GET /api/comparison/metadata/{upload_id}`
- `POST /api/comparison/compare`

## Run tests
```powershell
python -m pytest -q
```

The suite includes integration-style endpoint tests in `tests/test_api_endpoints.py`.

## Notes
- Uploads are extracted under `uploads/`.
- Summaries are stored under `summaries/{upload_id}/file_summaries.json`.
- Query answers work in template mode without AI; when Gemini is configured, query generation uses retry + fallback behavior.

## Changelog
See `CHANGELOG.md` for phase-by-phase upgrade details.
