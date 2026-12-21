from typing import ClassVar


class ServiceDatabaseRouter:
    databases: ClassVar[dict[str, str]] = {
        "movies": "content",
        "notifications": "notifications",
    }

    def db_for_read(self, model, **_hints):
        return self.databases.get(model._meta.app_label)

    db_for_write = db_for_read

    def allow_relation(self, obj1, obj2, **_hints):
        first = self.db_for_read(obj1)
        second = self.db_for_read(obj2)
        if first is None and second is None:
            return None
        return first == second

    def allow_migrate(self, db, app_label, **_hints):
        return db == "default" and app_label not in self.databases
