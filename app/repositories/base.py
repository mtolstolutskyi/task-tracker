from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

from app.database import Base
from app.pagination import PageParams


class BaseRepository[ModelT: Base]:
    model: type[ModelT]

    def __init__(self, session: Session):
        self.session = session

    def get(self, obj_id: int) -> ModelT | None:
        return self.session.get(self.model, obj_id)

    def list_all(self) -> list[ModelT]:
        return list(self.session.scalars(select(self.model).order_by(self.model.id)))

    def paginate(self, stmt: Select, params: PageParams) -> tuple[list[ModelT], int]:
        count_stmt = select(func.count()).select_from(
            stmt.order_by(None).options().with_only_columns(self.model.id).subquery()
        )
        total = self.session.scalar(count_stmt) or 0
        items = self.session.scalars(stmt.offset(params.offset).limit(params.size)).unique()
        return list(items), total

    def add(self, obj: ModelT) -> ModelT:
        self.session.add(obj)
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def save(self, obj: ModelT) -> ModelT:
        self.session.commit()
        self.session.refresh(obj)
        return obj

    def delete(self, obj: ModelT) -> None:
        self.session.delete(obj)
        self.session.commit()
