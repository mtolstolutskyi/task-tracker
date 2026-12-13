from datetime import date, datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, Field

from app.models import TaskPriority, TaskStatus, UserRole


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class InputModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def check_password(value: str) -> str:
    if len(value.encode()) > 72:
        raise ValueError("Password is too long (max 72 bytes)")
    if value.isdigit() or value.isalpha():
        raise ValueError("Password must contain letters and digits")
    return value


Password = Annotated[str, Field(min_length=8), AfterValidator(check_password)]


class UserCreate(InputModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: Password
    role: UserRole = UserRole.member


class RegisterRequest(InputModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    password: Password


class LoginRequest(InputModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(InputModel):
    refresh_token: str = Field(min_length=10)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = Field(description="Час життя access-токена, секунд")


class UserUpdate(InputModel):
    email: EmailStr | None = None
    full_name: str | None = Field(None, min_length=2, max_length=120)
    role: UserRole | None = None


class UserBrief(ORMModel):
    id: int
    full_name: str
    email: str


class UserRead(ORMModel):
    id: int
    email: str
    full_name: str
    role: UserRole
    created_at: datetime


class ProjectCreate(InputModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = Field(None, max_length=2000)
    owner_id: int | None = Field(None, gt=0, description="Лише для admin; інакше власник - ви")


class ProjectUpdate(InputModel):
    name: str | None = Field(None, min_length=3, max_length=150)
    description: str | None = Field(None, max_length=2000)
    owner_id: int | None = Field(None, gt=0)


class ProjectRead(ORMModel):
    id: int
    name: str
    description: str | None
    created_at: datetime
    owner: UserBrief
    tasks_count: int


class TaskCreate(InputModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(None, max_length=5000)
    status: TaskStatus = TaskStatus.todo
    priority: TaskPriority = TaskPriority.medium
    assignee_id: int | None = Field(None, gt=0)
    due_date: date | None = None


class TaskUpdate(InputModel):
    title: str | None = Field(None, min_length=3, max_length=200)
    description: str | None = Field(None, max_length=5000)
    status: TaskStatus | None = None
    priority: TaskPriority | None = None
    assignee_id: int | None = Field(None, gt=0)
    due_date: date | None = None


class TaskRead(ORMModel):
    id: int
    project_id: int
    title: str
    description: str | None
    status: TaskStatus
    priority: TaskPriority
    due_date: date | None
    created_at: datetime
    updated_at: datetime
    assignee: UserBrief | None


class ProjectDetail(ProjectRead):
    tasks: list[TaskRead]


class CommentCreate(InputModel):
    body: str = Field(min_length=1, max_length=2000)


class CommentRead(ORMModel):
    id: int
    task_id: int
    body: str
    created_at: datetime
    author: UserBrief


class ProjectBrief(ORMModel):
    id: int
    name: str


class AttachmentRead(ORMModel):
    id: int
    task_id: int
    filename: str
    content_type: str
    size: int
    created_at: datetime


class TaskDetail(TaskRead):
    project: ProjectBrief
    comments: list[CommentRead]
    attachments: list[AttachmentRead]


class FieldError(BaseModel):
    field: str
    message: str


class Problem(BaseModel):
    type: str = Field(examples=["/problems/not-found"])
    title: str = Field(examples=["Not Found"])
    status: int = Field(examples=[404])
    detail: str = Field(examples=["Task 9999 not found"])
    instance: str = Field(examples=["/tasks/9999"])
    errors: list[FieldError] | None = None


class HolidayRead(BaseModel):
    date: date
    name: str
    local_name: str


class HolidaysResponse(BaseModel):
    year: int
    country: str
    source: str = Field(description="api, cache або stale-cache")
    holidays: list[HolidayRead]


class DayCheck(BaseModel):
    date: date
    is_weekend: bool
    holiday: str | None
    working_day: bool


class JobRead(BaseModel):
    id: str
    kind: str
    status: str
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    result: dict | None
    error: str | None
