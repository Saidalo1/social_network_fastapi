# Configuration
VENV = .venv
PYTHON = $(VENV)/Scripts/python
PIP = $(VENV)/Scripts/pip
PYTEST = $(VENV)/Scripts/pytest
ALEMBIC = $(VENV)/Scripts/alembic

.PHONY: up down test test-docker mig-gen mig-up mig-down worker beat clean

up:
	docker-compose up --build

down:
	docker-compose down

test:
	pytest -v

test-docker:
	docker-compose run --rm web pytest -v
	docker-compose down

mig-gen:
	alembic revision --autogenerate -m "$(name)"

mig-up:
	alembic upgrade head

mig-down:
	alembic downgrade -1

worker:
	celery -A app.tasks.celery_app.celery_app worker --loglevel=info

beat:
	celery -A app.tasks.celery_app.celery_app beat --loglevel=info

clean:
	python -c "import pathlib; [p.unlink() for p in pathlib.Path('.').rglob('*.pyc')]; [p.rmdir() for p in pathlib.Path('.').rglob('__pycache__') if p.is_dir()]"
