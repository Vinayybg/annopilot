.PHONY: up down api-test web-build lint format

up:
	docker compose up --build

down:
	docker compose down

api-test:
	cd apps/api && python -m pytest -q

web-build:
	cd apps/web && npm ci && npm run build

lint:
	cd apps/api && ruff check . && ruff format --check .

format:
	cd apps/api && ruff check --fix . && ruff format .
