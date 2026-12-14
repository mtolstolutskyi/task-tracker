from sqlalchemy import ColumnElement, Select

from app.errors import AppError


class SortError(AppError):
    error_type = "invalid-sort"


def apply_sort(
    stmt: Select, sort: str | None, allowed: dict[str, ColumnElement], default: ColumnElement
) -> Select:
    if not sort:
        return stmt.order_by(default)
    clauses = []
    for raw in sort.split(","):
        key = raw.strip()
        descending = key.startswith("-")
        name = key.lstrip("-")
        if name not in allowed:
            options = ", ".join(sorted(allowed))
            raise SortError(f"Cannot sort by '{name}'. Allowed fields: {options}")
        column = allowed[name]
        clauses.append(column.desc() if descending else column.asc())
    return stmt.order_by(*clauses, default)
