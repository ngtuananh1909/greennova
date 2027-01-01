# GreenNova / HopRo Development Makefile (FastAPI + React Monorepo)

ESC := $(shell printf '\033')
BOLD := $(ESC)[1m
RESET := $(ESC)[0m
GREEN := $(ESC)[1;32m

# -- Paths
PATH_FRONT   = ./frontend
PATH_BACK    = ./backend
PATH_AGENTS  = ./services/agents
PATH_ENV_DEV = ./infra/env.d/development

# -- Docker
DOCKER_UID   = $(shell id -u)
DOCKER_GID   = $(shell id -g)
DOCKER_USER  = $(DOCKER_UID):$(DOCKER_GID)
COMPOSE      = DOCKER_USER=$(DOCKER_USER) docker compose
COMPOSE_EXEC = $(COMPOSE) exec
COMPOSE_RUN  = $(COMPOSE) run --rm
WAIT_DB      = @$(COMPOSE_RUN) dockerize -wait tcp://postgresql:5432 -timeout 60s

# -- Storage
GARAGE_BUCKET = meet-media-storage
STORAGE_FOLDERS = recordings transcripts summaries
STORAGE_DIRS = $(addprefix data/,$(STORAGE_FOLDERS))
AWS_CLI = garage-cors --endpoint-url=http://garage:9000

default: help

data/media:
	@mkdir -p data/media

data/static:
	@mkdir -p data/static

$(STORAGE_DIRS):
	@mkdir -p $@

# -- Environment
create-env-files: ## Copy dist env files into infra/env.d/development/
create-env-files: \
	$(PATH_ENV_DEV)/common \
	$(PATH_ENV_DEV)/garage \
	$(PATH_ENV_DEV)/postgresql \
	$(PATH_ENV_DEV)/kc_postgresql \
	$(PATH_ENV_DEV)/kube-secret \
	$(PATH_ENV_DEV)/multi_user_transcriber \
	$(PATH_ENV_DEV)/metadata_collector
.PHONY: create-env-files

$(PATH_ENV_DEV)/common:
	cp -n $(PATH_ENV_DEV)/common.dist $(PATH_ENV_DEV)/common
$(PATH_ENV_DEV)/postgresql:
	cp -n $(PATH_ENV_DEV)/postgresql.dist $(PATH_ENV_DEV)/postgresql
$(PATH_ENV_DEV)/kc_postgresql:
	cp -n $(PATH_ENV_DEV)/kc_postgresql.dist $(PATH_ENV_DEV)/kc_postgresql
$(PATH_ENV_DEV)/kube-secret:
	cp -n $(PATH_ENV_DEV)/kube-secret.dist $(PATH_ENV_DEV)/kube-secret
$(PATH_ENV_DEV)/garage:
	sed "s/^GARAGE_RPC_SECRET=.*/GARAGE_RPC_SECRET=$$(openssl rand -hex 32)/" \
		$(PATH_ENV_DEV)/garage.dist > $(PATH_ENV_DEV)/garage
$(PATH_ENV_DEV)/multi_user_transcriber:
	cp -n $(PATH_ENV_DEV)/multi_user_transcriber.dist $(PATH_ENV_DEV)/multi_user_transcriber
$(PATH_ENV_DEV)/metadata_collector:
	cp -n $(PATH_ENV_DEV)/metadata_collector.dist $(PATH_ENV_DEV)/metadata_collector

# -- Bootstrap & Lifecycle
bootstrap: ## Prepare env files, build containers, migrate DB, and start stack
bootstrap: data/media data/static create-env-files build migrate run
.PHONY: bootstrap

build: ## Build backend, frontend, and agent containers
	@$(COMPOSE) build backend frontend multi-user-transcriber-dev
.PHONY: build

run: ## Start backend, celery-worker, celery-beat, nginx, livekit, and frontend
	@$(COMPOSE) up -d postgresql redis garage garage-cors mailcatcher
	@$(WAIT_DB)
	@$(COMPOSE) up -d --build backend celery-worker celery-beat nginx livekit frontend
.PHONY: run

down: ## Stop and remove containers, networks, and orphan services
	@$(COMPOSE) down --remove-orphans
.PHONY: down

stop: ## Stop running containers
	@$(COMPOSE) stop
.PHONY: stop

status: ## Show docker compose status
	@$(COMPOSE) ps
.PHONY: status

logs: ## Follow FastAPI backend logs
	@$(COMPOSE) logs -f backend
.PHONY: logs

# -- Backend (FastAPI + SQLAlchemy 2.0 + Alembic)
backend-install: ## Install backend dependencies with uv
	cd $(PATH_BACK) && uv sync
.PHONY: backend-install

backend-dev: ## Run FastAPI locally with hot reload
	cd $(PATH_BACK) && uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
.PHONY: backend-dev

migrate: ## Run Alembic migrations to head
	cd $(PATH_BACK) && uv run alembic upgrade head
.PHONY: migrate

makemigrations: ## Autogenerate a new Alembic revision (usage: make makemigrations MSG="...")
	cd $(PATH_BACK) && uv run alembic revision --autogenerate -m "$(MSG)"
.PHONY: makemigrations

lint-back: ## Run ruff check and format check on backend/
	cd $(PATH_BACK) && uv run ruff check . && uv run ruff format --check .
.PHONY: lint-back

test-back: ## Run FastAPI pytest suite
	cd $(PATH_BACK) && uv run pytest -q
.PHONY: test-back

# -- Frontend (React 18 + Vite 8 + Panda CSS)
frontend-install: ## Install frontend dependencies
	cd $(PATH_FRONT) && npm install
.PHONY: frontend-install

frontend-dev: ## Run frontend dev server
	cd $(PATH_FRONT) && npm run dev
.PHONY: frontend-dev

frontend-lint: ## Run frontend ESLint
	cd $(PATH_FRONT) && npm run lint
.PHONY: frontend-lint

frontend-build: ## Typecheck and build frontend
	cd $(PATH_FRONT) && npm run typecheck && npm run build
.PHONY: frontend-build

test-frontend: ## Run frontend unit tests
	cd $(PATH_FRONT) && npm test
.PHONY: test-frontend

# -- Combined checks
lint: lint-back frontend-lint ## Lint backend and frontend
.PHONY: lint

test: test-back test-frontend ## Run backend and frontend test suites
.PHONY: test

# -- Help
help:
	@echo "$(BOLD)GreenNova / HopRo Makefile$(RESET)"
	@grep -E '^[a-zA-Z0-9_-]+:.*?## .*$$' $(firstword $(MAKEFILE_LIST)) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "$(GREEN)%-28s$(RESET) %s\n", $$1, $$2}'
.PHONY: help
