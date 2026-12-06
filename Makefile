# Agent Core API - Makefile
# Usage: make dev   (serveur de développement avec rechargement)
#        make prod  (serveur de production sans rechargement)

PYTHON := .venv/Scripts/python.exe
HOST ?= 0.0.0.0
PORT ?= 8000
WORKERS ?= 1

.PHONY: dev prod migrate

dev:
	$(PYTHON) -m uvicorn app.main:app --reload --host 127.0.0.1 --port $(PORT)

prod:
	$(PYTHON) -m uvicorn app.main:app --host $(HOST) --port $(PORT) --workers $(WORKERS)

migrate:
	$(PYTHON) -m alembic upgrade head
