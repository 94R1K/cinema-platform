typecheck:
	cd services/admin-panel/src && poetry run mypy --show-traceback .
	cd services/auth/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/content/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/etl/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/metricks-api/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/metrics-etl/src && poetry run mypy --show-traceback --explicit-package-bases .
	cd services/ugc-api/src && poetry run mypy --show-traceback --explicit-package-bases .
