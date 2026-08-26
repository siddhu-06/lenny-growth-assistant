.PHONY: up down logs test ingest

up:
	docker compose up --build

down:
	docker compose down

logs:
	docker compose logs -f api web

test:
	docker compose run --rm api pytest
	docker compose run --rm web npm test -- --run

ingest:
	docker compose run --rm -e AUTO_INGEST_LIMIT=0 api python -m app.ingestion
