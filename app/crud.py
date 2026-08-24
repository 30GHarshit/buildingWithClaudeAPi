from sqlalchemy.orm import Session
from app import models, schemas
from app.auth import hash_password
from app.models import StatusEnum, PriorityEnum


def create_user(db: Session, user: schemas.UserCreate) -> models.User:
    hashed = hash_password(user.password)
    db_user = models.User(email=user.email, hashed_password=hashed)
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_user_by_email(db: Session, email: str) -> models.User | None:
    return db.query(models.User).filter(models.User.email == email).first()


def create_task(db: Session, task: schemas.TaskCreate, owner_id: int) -> models.Task:
    db_task = models.Task(**task.model_dump(), owner_id=owner_id)
    db.add(db_task)
    db.commit()
    db.refresh(db_task)
    return db_task


def get_tasks_by_owner(db: Session, owner_id: int):
    return db.query(models.Task).filter(models.Task.owner_id == owner_id).all()

def get_task(db: Session, task_id: int, owner_id: int) -> models.Task | None:
    return (
        db.query(models.Task)
        .filter(models.Task.id == task_id, models.Task.owner_id == owner_id)
        .first()
    )


def update_task(db: Session, db_task: models.Task, task_update: schemas.TaskUpdate) -> models.Task:
    update_data = task_update.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_task, field, value)
    db.commit()
    db.refresh(db_task)
    return db_task


def delete_task(db: Session, db_task: models.Task) -> None:
    db.delete(db_task)
    db.commit()



def get_tasks_by_owner(
    db: Session,
    owner_id: int,
    status: StatusEnum | None = None,
    priority: PriorityEnum | None = None,
    sort_by: str = "created_at",
):
    query = db.query(models.Task).filter(models.Task.owner_id == owner_id)

    if status is not None:
        query = query.filter(models.Task.status == status)
    if priority is not None:
        query = query.filter(models.Task.priority == priority)

    sort_column = getattr(models.Task, sort_by, models.Task.created_at)
    query = query.order_by(sort_column)

    return query.all()