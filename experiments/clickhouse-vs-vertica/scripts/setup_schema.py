import argparse
from pathlib import Path

from config import ROOT
from db import close_connection, connect


def statements_from_file(path: Path) -> list[str]:
    text = path.read_text(encoding="utf-8")
    return [statement.strip() for statement in text.split(";") if
            statement.strip()]


def setup(engine: str) -> None:
    connection = connect(engine)
    try:
        sql_file = ROOT / "schema" / f"{engine}.sql"
        for statement in statements_from_file(sql_file):
            if engine == "clickhouse":
                connection.execute(statement)
            else:
                cursor = connection.cursor()
                try:
                    cursor.execute(statement)
                finally:
                    cursor.close()
        print(f"Схема {engine} подготовлена: {sql_file}")
    finally:
        close_connection(connection)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--engine", choices=("clickhouse", "vertica", "both"), default="both"
    )
    args = parser.parse_args()
    engines = ("clickhouse", "vertica") if args.engine == "both" else (
        args.engine,
    )
    for engine in engines:
        setup(engine)


if __name__ == "__main__":
    main()
