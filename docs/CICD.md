# LearnLens CI/CD

## Workflows

- **CI** (`.github/workflows/ci.yml`) installs the application and test dependencies on Python 3.11, compiles the repository, runs the full pytest suite, and checks dependency consistency. It runs for pushes and pull requests targeting `feature/learnlens-2.0` or `main`.
- **Docker validation** (`.github/workflows/docker.yml`) validates the Compose configuration and builds the production Docker image on pushes and pull requests. It does not publish images.
- **MLOps checks** (`.github/workflows/learnlens-mlops.yml`) runs the dependency-light MLOps and offline-evaluation tests.
- **CD** (`.github/workflows/cd.yml`) publishes the Docker image to GitHub Container Registry (GHCR) when code is pushed to `main`, a `vX.Y.Z` tag is pushed, or the workflow is manually dispatched. Pull requests never publish images.

## Published image

The image is published as `ghcr.io/<owner>/<repository>`. Tags include the branch/tag reference, a commit-SHA tag, and `latest` for pushes to `main`. The package is associated with this GitHub repository.

## Required GitHub settings

1. In **Settings → Actions → General → Workflow permissions**, allow workflows to read repository contents. The CD job declares `packages: write` only for its publishing job and uses the built-in `GITHUB_TOKEN`; no personal access token or external secret is required.
2. Ensure GitHub Actions are enabled for the repository.
3. If the GHCR package already exists separately, configure its package access to allow the repository's Actions workflow to publish.

## Local checks

```bash
python -m pip install -r requirements.txt -r requirements-dev.txt
python -m compileall -q .
python -m pytest -q
python -m pip check
docker compose config --quiet
docker compose build
```

The CI suite does not contact Ollama, Gemini, or other paid/live AI services. Tests should mock external model calls. TensorFlow remains optional for normal Python installs; tests that require it may skip when it is absent.

## Scope and limitations

This pipeline builds and publishes a container image; it does not deploy to a hosting provider or automatically run database migrations. The Streamlit health check verifies that the HTTP health endpoint responds, not that every optional model or external integration is available.
