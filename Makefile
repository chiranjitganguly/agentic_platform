.PHONY: help install sync test lint format type-check pre-commit docker-up docker-down docker-logs clean

help:
	@echo "Agent Platform - Development Commands"
	@echo ""
	@echo "Setup:"
	@echo "  make install        - Install dependencies with uv"
	@echo "  make sync           - Sync uv dependencies"
	@echo "  make pre-commit     - Install pre-commit hooks"
	@echo ""
	@echo "Development:"
	@echo "  make docker-up      - Start Docker Compose (core profile)"
	@echo "  make docker-up-full - Start all services"
	@echo "  make docker-down    - Stop Docker Compose"
	@echo "  make docker-logs    - View service logs"
	@echo ""
	@echo "Testing & Quality:"
	@echo "  make test           - Run all tests"
	@echo "  make test-cov       - Run tests with coverage"
	@echo "  make lint           - Run ruff linter"
	@echo "  make format         - Format code with ruff"
	@echo "  make type-check     - Run mypy type checker"
	@echo "  make pre-commit     - Run pre-commit hooks"
	@echo "  make quality        - Run all quality checks"
	@echo ""
	@echo "Cleanup:"
	@echo "  make clean          - Remove build artifacts"
	@echo "  make clean-docker   - Remove containers and volumes"

install:
	pip install uv
	uv sync

sync:
	uv sync

test:
	uv run pytest tests/ -v

test-cov:
	uv run pytest tests/ -v --cov=services --cov-report=html

lint:
	uv run ruff check services/

format:
	uv run ruff format services/

type-check:
	uv run mypy services/

pre-commit:
	pre-commit install
	pre-commit run --all-files

quality: lint type-check test-cov
	@echo "✅ All quality checks passed!"

docker-up:
	docker compose --profile core up -d

docker-up-full:
	docker compose up -d

docker-down:
	docker compose down

docker-logs:
	docker compose logs -f

docker-clean:
	docker compose down -v
	docker system prune -f

clean:
	find . -type d -name __pycache__ -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .mypy_cache .coverage htmlcov dist build *.egg-info

clean-all: clean docker-clean
	@echo "✅ Full cleanup complete!"
