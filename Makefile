.PHONY: install api test lint migrate seed web mobile compose up down fmt

install:
	python3 -m venv backend/.venv
	backend/.venv/bin/pip install -e "backend[dev]"
	npm install

api:
	cd backend && ../backend/.venv/bin/uvicorn app.main:app --reload --port 8000

migrate:
	cd backend && ../backend/.venv/bin/alembic upgrade head

seed:
	cd backend && ../backend/.venv/bin/python -m app.seed

test:
	cd backend && ../backend/.venv/bin/pytest -q

lint:
	cd backend && ../backend/.venv/bin/ruff check app tests
	npm run typecheck

web:
	npm run dev:web

mobile:
	npm run dev:mobile

up:
	docker compose up --build

down:
	docker compose down
