from pathlib import Path
from fastapi import APIRouter, Request, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from jinja2 import Environment, FileSystemLoader

from app.database import get_db
from app.models import EvaluationBatch, EvaluationTask, TaskResult, Score, TaskStatus

router = APIRouter(tags=["web"])

BASE_DIR = Path(__file__).resolve().parent.parent.parent
TEMPLATE_DIR = BASE_DIR / "app" / "templates"

jinja_env = Environment(
    loader=FileSystemLoader(str(TEMPLATE_DIR)),
)


@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    template = jinja_env.get_template("index.html")
    html_content = template.render(request=request)
    return HTMLResponse(content=html_content)


@router.get("/test-template", response_class=HTMLResponse)
async def test_template(request: Request):
    template = jinja_env.get_template("test.html")
    html_content = template.render(request=request)
    return HTMLResponse(content=html_content)


@router.get("/stats")
async def get_dashboard_stats(db: AsyncSession = Depends(get_db)):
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
