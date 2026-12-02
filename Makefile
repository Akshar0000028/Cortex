.PHONY: up test lint web
up:
	docker compose up --build
test:
	python -m pytest backend/tests
lint:
	python -m ruff check --config pyproject.toml backend packages/python-sdk
	cd frontend && npm run lint
web:
	cd frontend && npm run dev
