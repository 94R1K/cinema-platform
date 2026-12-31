.PHONY: typecheck lint check

typecheck:
	cd services/admin-panel/src && poetry run mypy --show-traceback .
	cd services/auth/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/content/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/etl/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/metricks-api/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/metrics-etl/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/notification-api && poetry run mypy --show-traceback src tests
	cd services/notification-worker && poetry run mypy --show-traceback src tests
	cd services/ugc-api/src && poetry run mypy --show-traceback --explicit-package-bases .

lint:
	cd services/admin-panel/src && poetry run ruff check . && poetry run ruff format --check .
	cd services/auth/src && poetry run ruff check . && poetry run ruff format --check .
	cd services/content/src && poetry run ruff check . && poetry run ruff format --check .
	cd services/etl/src && poetry run ruff check . && poetry run ruff format --check .
	cd services/metricks-api/src && poetry run ruff check . && poetry run ruff format --check .
	cd services/metrics-etl/src && poetry run ruff check . && poetry run ruff format --check .
	cd services/notification-api && poetry run ruff check src tests && poetry run ruff format --check src tests
	cd services/notification-worker && poetry run ruff check src tests && poetry run ruff format --check src tests
	cd services/ugc-api/src && poetry run ruff check . && poetry run ruff format --check .

check: lint typecheck
