.PHONY: install test run dev deploy clean

install:
	pip install -r requirements.txt

# Run the full suite against the in-memory backend — no GCP creds needed.
test:
	ENV=test GEMINI_API_KEY=test-key pytest tests/ -v

# Local dev server (in-memory storage, auto-reload).
run dev:
	GEMINI_API_KEY=$${GEMINI_API_KEY:-test-key} uvicorn app.main:app --reload --port 8080

# Build + deploy to Cloud Run via Cloud Build.
deploy:
	gcloud builds submit --config cloudbuild.yaml --substitutions=COMMIT_SHA=$$(git rev-parse HEAD)

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	rm -rf .pytest_cache
