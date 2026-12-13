from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models import TaskPriority, TaskStatus, UserRole


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserCreate(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=120)
    role: UserRole = UserRole.member


class UserUpdate(BaseModel):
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


class ProjectCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = Field(None, max_length=2000)
    owner_id: int = Field(gt=0)


class ProjectUpdate(BaseModel):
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


class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    description: str | None = Field(None, max_length=5000)
    status: TaskStatus = TaskStatus.todo
    priority: TaskPriority = TaskPriority.medium
    assignee_id: int | None = Field(None, gt=0)
    due_date: date | None = None


class TaskUpdate(BaseModel):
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


class CommentCreate(BaseModel):
    author_id: int = Field(gt=0)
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
