from fastapi import FastAPI, Depends, HTTPException
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import DeclarativeBase, sessionmaker, Mapped, mapped_column
from sqlalchemy import String, Boolean, select
from pydantic import BaseModel
import os


DATABASE_URL = os.environ["DATABASE_URL"].replace("postgresql://", "postgresql+asyncpg://")

engine = create_async_engine(DATABASE_URL)
SessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

# Модуль
class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200))
    done: Mapped[bool] = mapped_column(Boolean, default=False)

# Pydantic схемы
class TaskCreate(BaseModel):
    title: str

class TaskRead(BaseModel):
    id: int
    title: str
    done: bool

    model_config = {"from_attributes": True}

# Приложение
app = FastAPI()

async def get_db():
    async with SessionLocal() as session:
        yield session

# Создаются таблицы при старте
@app.on_event("startup")
async def startup():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

# Роуты
@app.get("/tasks/", response_model=list[TaskRead])
async def get_todos(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Task))
    return result.scalars().all()

@app.post("/tasks/", response_model=TaskRead)
async def create_todo(data: TaskCreate, db: AsyncSession = Depends(get_db)):
    task = Task(title=data.title)
    db.add(task)
    await db.commit()
    await db.refresh(task)
    return task

@app.patch("/tasks/{task_id}/done", response_model=TaskRead)
async def mark_done(todo_id: int, db: AsyncSession = Depends(get_db)):
    task = await db.get(Task, todo_id)
    if not task:
        raise HTTPException(status_code=404, detail="Не найдено")
    task.done = True
    await db.commit()
    await db.refresh(task)
    return task

@app.delete("/tasks/{task_id}")
async def delete_todo(task_id: int, db: AsyncSession = Depends(get_db)):
    todo = await db.get(Task, task_id)
    if not todo:
        raise HTTPException(status_code=404, detail="Не найдено")
    await db.delete(todo)
    await db.commit()
    return {"deleted": task_id}