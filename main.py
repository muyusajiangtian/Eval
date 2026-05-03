from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from jinja2 import Environment, FileSystemLoader
import uvicorn

BASE_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = BASE_DIR / "app" / "templates"

jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
)

from app.config import get_settings
from app.database import init_db, async_session_maker
from app.routers import tasks, config, websocket

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title=settings.APP_NAME,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(tasks.router)
app.include_router(config.router)
app.include_router(websocket.router)


@app.get("/health")
async def health_check():
    return {"status": "ok", "app": settings.APP_NAME}


@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    template = jinja_env.get_template("index.html")
    html_content = template.render(request=request)
    return HTMLResponse(content=html_content)


@app.get("/stats")
async def get_dashboard_stats():
    from sqlalchemy import select, func
    from app.database import async_session_maker
    from app.models import EvaluationBatch, EvaluationTask, TaskResult, Score, TaskStatus
    
    async with async_session_maker() as db:
        batch_count = await db.execute(select(func.count(EvaluationBatch.id)))
        total_batches = batch_count.scalar() or 0
        
        running_batch_count = await db.execute(
            select(func.count(EvaluationBatch.id)).where(
                EvaluationBatch.status.in_([TaskStatus.RUNNING, TaskStatus.PENDING])
            )
        )
        running_batches = running_batch_count.scalar() or 0
        
        completed_batch_count = await db.execute(
            select(func.count(EvaluationBatch.id)).where(
                EvaluationBatch.status == TaskStatus.COMPLETED
            )
        )
        completed_batches = completed_batch_count.scalar() or 0
        
        task_count = await db.execute(select(func.count(EvaluationTask.id)))
        total_tasks = task_count.scalar() or 0
        
        running_task_count = await db.execute(
            select(func.count(EvaluationTask.id)).where(
                EvaluationTask.status.in_([TaskStatus.RUNNING, TaskStatus.PENDING])
            )
        )
        running_tasks = running_task_count.scalar() or 0
        
        completed_task_count = await db.execute(
            select(func.count(EvaluationTask.id)).where(
                EvaluationTask.status == TaskStatus.COMPLETED
            )
        )
        completed_tasks = completed_task_count.scalar() or 0
        
        result = await db.execute(select(TaskResult.model_name, func.count(TaskResult.id)).group_by(TaskResult.model_name))
        model_counts = result.all()
        
        model_stats = {}
        for model_name, count in model_counts:
            score_result = await db.execute(
                select(func.avg(Score.score)).where(
                    Score.result_id.in_(
                        select(TaskResult.id).where(TaskResult.model_name == model_name)
                    )
                )
            )
            avg_score = score_result.scalar() or 0.0
            
            model_stats[model_name] = {
                "total_results": count,
                "average_score": round(float(avg_score), 4) if avg_score else 0.0,
            }
        
        return {
            "total_batches": total_batches,
            "running_batches": running_batches,
            "completed_batches": completed_batches,
            "total_tasks": total_tasks,
            "running_tasks": running_tasks,
            "completed_tasks": completed_tasks,
            "model_stats": model_stats,
        }


if __name__ == "__main__":
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
    )
