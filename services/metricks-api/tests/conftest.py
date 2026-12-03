"""Подготовка настроек до импорта приложения в тестах."""

import os
from pathlib import Path

os.environ.setdefault(
    "JWT_PUBLIC_KEY_PATH", str(Path(__file__).with_name("test-public-key.pem"))
)
