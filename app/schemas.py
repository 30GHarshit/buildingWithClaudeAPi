from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr
from app.models import PriorityEnum, StatusEnum


class UserCreate(BaseModel):
    email: EmailStr
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr


class TaskCreate(BaseModel):
    title: str
    description: str | None = None
    due_date: datetime | None = None
    priority: PriorityEnum = PriorityEnum.medium
    status: StatusEnum = StatusEnum.todo


class TaskUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    due_date: datetime | None = None
    priority: PriorityEnum | None = None
    status: StatusEnum | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None = None
    due_date: datetime | None = None
    priority: PriorityEnum
    status: StatusEnum
    owner_id: int
    created_at: datetime