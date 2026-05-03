import uuid
import asyncio
from datetime import datetime
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database import get_db, async_session_maker
from app.models import (
    EvaluationBatch,
    EvaluationTask,
    TaskResult,
    Score,
    TaskStatus,
)
from app.schemas import (
    TaskSubmitRequest,
    TaskSubmitResponse,
    TaskResponse,
    BatchResponse,
    TaskResultResponse,
    ScoreResponse,
)
from app.task_executor import execute_batch

router = APIRouter(prefix="/tasks", tags=["tasks"])


def parse_list_field(value):
    if isinstance(value, str):
        import json
        try:
            return json.loads(value)
        except Exception:
            try:
                return eval(value)
            except Exception:
                return []
    return value


@router.post("", response_model=TaskSubmitResponse)
async def submit_tasks(
    request: TaskSubmitRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    import json
    
    batch_id = str(uuid.uuid4())
    batch = EvaluationBatch(
        id=batch_id,
        status=TaskStatus.PENDING,
    )
    db.add(batch)
    
    for item in request.tasks:
        task_id = str(uuid.uuid4())
        task = EvaluationTask(
            id=task_id,
            batch_id=batch_id,
            prompt=item.prompt,
            expected_output=item.expected_output,
            models=json.dumps(item.models),
            metrics=json.dumps(item.metrics),
            status=TaskStatus.PENDING,
        )
        db.add(task)
    
    await db.commit()
    
    background_tasks.add_task(execute_batch, batch_id, async_session_maker)
    
    return TaskSubmitResponse(
        batch_id=batch_id,
        total_tasks=len(request.tasks),
        status="accepted",
    )


@router.get("", response_model=List[BatchResponse])
async def list_batches(
    skip: int = 0,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(EvaluationBatch).order_by(EvaluationBatch.created_at.desc()).offset(skip).limit(limit)
    )
    batches = result.scalars().all()
    
    response_batches = []
    for batch in batches:
        count_result = await db.execute(
            select(func.count(EvaluationTask.id)).where(EvaluationTask.batch_id == batch.id)
        )
        task_count = count_result.scalar() or 0
        
        response_batches.append(BatchResponse(
            id=batch.id,
            created_at=batch.created_at,
            status=batch.status,
            completed_at=batch.completed_at,
            tasks_count=task_count,
        ))
    
    return response_batches


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(EvaluationTask).where(EvaluationTask.id == task_id)
    )
    task = result.scalar_one_or_none()
    
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
    
    result = await db.execute(
        select(TaskResult).where(TaskResult.task_id == task_id)
    )
    task_results = result.scalars().all()
    
    result_responses = []
    for task_result in task_results:
        score_result = await db.execute(
            select(Score).where(Score.result_id == task_result.id)
        )
        scores = score_result.scalars().all()
        
        score_responses = [
            ScoreResponse(
                id=s.id,
                metric_type=s.metric_type.value,
                score=s.score,
                justification=s.justification,
                created_at=s.created_at,
            )
            for s in scores
        ]
        
        result_responses.append(TaskResultResponse(
            id=task_result.id,
            model_name=task_result.model_name,
            generated_output=task_result.generated_output,
            latency_ms=task_result.latency_ms,
            created_at=task_result.created_at,
            scores=score_responses,
        ))
    
    return TaskResponse(
        id=task.id,
        batch_id=task.batch_id,
        prompt=task.prompt,
        expected_output=task.expected_output,
        models=parse_list_field(task.models),
        metrics=parse_list_field(task.metrics),
        status=task.status,
        created_at=task.created_at,
        completed_at=task.completed_at,
        error_message=task.error_message,
        results=result_responses,
    )


@router.get("/batch/{batch_id}", response_model=List[TaskResponse])
async def get_batch_tasks(
    batch_id: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(EvaluationTask).where(EvaluationTask.batch_id == batch_id).order_by(EvaluationTask.created_at)
    )
    tasks = result.scalars().all()
    
    if not tasks:
        batch_result = await db.execute(
            select(EvaluationBatch).where(EvaluationBatch.id == batch_id)
        )
        if not batch_result.scalar_one_or_none():
            raise HTTPException(status_code=404, detail="Batch not found")
    
    task_responses = []
    for task in tasks:
        result = await db.execute(
            select(TaskResult).where(TaskResult.task_id == task.id)
        )
        task_results = result.scalars().all()
        
        result_responses = []
        for task_result in task_results:
            score_result = await db.execute(
                select(Score).where(Score.result_id == task_result.id)
            )
            scores = score_result.scalars().all()
            
            score_responses = [
                ScoreResponse(
                    id=s.id,
                    metric_type=s.metric_type.value,
                    score=s.score,
                    justification=s.justification,
                    created_at=s.created_at,
                )
                for s in scores
            ]
            
            result_responses.append(TaskResultResponse(
                id=task_result.id,
                model_name=task_result.model_name,
                generated_output=task_result.generated_output,
                latency_ms=task_result.latency_ms,
                created_at=task_result.created_at,
                scores=score_responses,
            ))
        
        task_responses.append(TaskResponse(
            id=task.id,
            batch_id=task.batch_id,
            prompt=task.prompt,
            expected_output=task.expected_output,
            models=parse_list_field(task.models),
            metrics=parse_list_field(task.metrics),
            status=task.status,
            created_at=task.created_at,
            completed_at=task.completed_at,
            error_message=task.error_message,
            results=result_responses,
        ))
    
    return task_responses
