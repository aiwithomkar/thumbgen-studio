# ThumbGen AI

Next.js and FastAPI thumbnail studio for channel analysis, design iteration and image generation.

Analyze a channel, use its visual references and transcript to draft a thumbnail, then iterate on the result. The browser interface and generation pipeline run as separate applications.

## Run locally

Node 22+ and Python 3.12+ with pip.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --port 8000
```

In a second terminal run npm --prefix frontend ci and npm --prefix frontend run dev. Open http://localhost:3000. The API exposes /api/health. Channel retrieval requires network access. Actual model or image generation requires credentials or an authenticated CLI for the provider you select. See [config.py](backend/config.py) and [generator.py](backend/generator.py).

## Source layout

[frontend/app/](frontend/app/) contains the Next.js analysis and generation screens. [backend/main.py](backend/main.py) exposes the FastAPI routes. [backend/pipeline.py](backend/pipeline.py) connects channel analysis, image generation and quality checks. Jobs and outputs are saved locally under data/.

## Verify

```sh
npm --prefix frontend run build
```
