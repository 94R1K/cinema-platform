typecheck:
	cd services/admin-panel/src && mypy --show-traceback .
	cd services/auth/src && mypy --show-traceback --explicit-package-bases .
	cd services/content/src && mypy --show-traceback --explicit-package-bases .
	cd services/etl/src && mypy --show-traceback --explicit-package-bases .
	cd services/metricks-api/src && mypy --show-traceback --explicit-package-bases .
	cd services/metrics-etl/src && mypy --show-traceback --explicit-package-bases .
