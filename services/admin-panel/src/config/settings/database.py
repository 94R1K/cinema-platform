import os


DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ["POSTGRES_HOST"],
        "PORT": os.getenv("POSTGRES_PORT", "5432"),
    },
    "content": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["CONTENT_POSTGRES_DB"],
        "USER": os.environ["CONTENT_POSTGRES_USER"],
        "PASSWORD": os.environ["CONTENT_POSTGRES_PASSWORD"],
        "HOST": os.environ["CONTENT_POSTGRES_HOST"],
        "PORT": os.getenv("CONTENT_POSTGRES_PORT", "5432"),
    },
    "notifications": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["NOTIFICATIONS_POSTGRES_DB"],
        "USER": os.environ["NOTIFICATIONS_POSTGRES_USER"],
        "PASSWORD": os.environ["NOTIFICATIONS_POSTGRES_PASSWORD"],
        "HOST": os.environ["NOTIFICATIONS_POSTGRES_HOST"],
        "PORT": os.getenv("NOTIFICATIONS_POSTGRES_PORT", "5432"),
        "OPTIONS": {"options": "-c search_path=notifications"},
    },
}


DATABASE_ROUTERS = [
    "config.db_router.ServiceDatabaseRouter",
]
