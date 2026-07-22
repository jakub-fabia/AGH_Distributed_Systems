# TravelReady

Travel assistant web service that aggregates data from multiple APIs to help plan trips.

## Setup

```bash
# Install uv if not already installed
curl -LsSf https://astral.sh/uv/install.sh | sh

# Create virtual environment and install dependencies
uv sync

cp .env.example .env
# Fill in your API keys in .env
```

## Run

```bash
uv run uvicorn main:app --reload --port 8000
```

App available at: http://localhost:8000
Swagger UI at: http://localhost:8000/docs
