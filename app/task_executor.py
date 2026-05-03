import asyncio
import uuid
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update

from app.models import (
    EvaluationBatch,
    EvaluationTask,
    TaskResult,
    Score,
    TaskStatus,
    MetricType,
    ModelConfig,
)
from app.adapters import ModelAdapterRegistry
from app.scoring import score_result
from app.websocket_manager import send_task_update, send_batch_update


class ModelAdapterPool:
    def __init__(self):
        self._adapters: Dict[str, Any] = {}
        self._lock = asyncio.Lock()
    
    async def get_or_create_adapter(
        self, 
        model_identifier: str,
        db: AsyncSession
    ) -> Any:
        async with self._lock:
            if model_identifier in self._adapters:
                return self._adapters[model_identifier]
            
            result = await db.execute(
                select(ModelConfig).where(ModelConfig.id == model_identifier)
            )
            config = result.scalar_one_or_none()
            
            if config:
                provider = config.provider
                adapter_cls = ModelAdapterRegistry.get(provider)
                adapter = adapter_cls(
                    api_key=config.api_key,
                    base_url=config.base_url,
                    model_name=config.model_name,
                )
            else:
                parts = model_identifier.split(":", 1)
                provider = parts[0]
                model_name = parts[1] if len(parts) > 1 else None
                adapter_cls = ModelAdapterRegistry.get(provider)
                adapter = adapter_cls(model_name=model_name)
            
            self._adapters[model_identifier] = adapter
            return adapter


adapter_pool = ModelAdapterPool()


async def execute_single_model_task(
    task: EvaluationTask,
    model_identifier: str,
    db: AsyncSession,
) -> Dict[str, Any]:
    adapter = await adapter_pool.get_or_create_adapter(model_identifier, db)
    
    result = await adapter.generate(task.prompt)
    
    task_result = TaskResult(
        id=str(uuid.uuid4()),
        task_id=task.id,
        model_name=model_identifier,
        generated_output=result["output"],
        latency_ms=result["latency_ms"],
    )
    db.add(task_result)
    await db.flush()
    
    metrics = eval(task.metrics) if isinstance(task.metrics, str) else task.metrics
    scores_data = []
    
    for metric_str in metrics:
        try:
            metric_type = MetricType(metric_str)
            score_value, justification = await score_result(
                metric_type=metric_type,
                generated_output=result["output"],
                expected_output=task.expected_output,
                prompt=task.prompt,
            )
            
            score = Score(
                id=str(uuid.uuid4()),
                result_id=task_result.id,
                metric_type=metric_type,
                score=score_value,
                justification=justification,
            )
            db.add(score)
            scores_data.append({
                "metric": metric_type.value,
                "score": score_value,
                "justification": justification,
            })
        except Exception as e:
            scores_data.append({
                "metric": metric_str,
                "score": 0.0,
                "error": str(e),
            })
    
    await db.flush()
    
    return {
        "model": model_identifier,
        "output": result["output"],
        "latency_ms": result["latency_ms"],
        "scores": scores_data,
    }


async def execute_task(
    task: EvaluationTask,
    batch: EvaluationBatch,
    db: AsyncSession,
):
    await send_task_update(
        task_id=task.id,
        batch_id=batch.id,
        status=TaskStatus.RUNNING,
    )
    
    task.status = TaskStatus.RUNNING
    await db.flush()
    
    models = eval(task.models) if isinstance(task.models, str) else task.models
    total_models = len(models)
    completed_models = 0
    
    results_by_model = {}
    
    for model_identifier in models:
        try:
            await send_task_update(
                task_id=task.id,
                batch_id=batch.id,
                status=TaskStatus.RUNNING,
                model=model_identifier,
                progress={
                    "current": model_identifier,
                    "completed": completed_models,
                    "total": total_models,
                }
            )
            
            result = await execute_single_model_task(task, model_identifier, db)
            results_by_model[model_identifier] = result
            completed_models += 1
            
            await send_task_update(
                task_id=task.id,
                batch_id=batch.id,
                status=TaskStatus.RUNNING,
                model=model_identifier,
                progress={
                    "current": model_identifier,
                    "completed": completed_models,
                    "total": total_models,
                },
                result=result,
            )
            
        except Exception as e:
            task.error_message = f"Model {model_identifier} failed: {str(e)}"
            await db.flush()
            
            await send_task_update(
                task_id=task.id,
                batch_id=batch.id,
                status=TaskStatus.RUNNING,
                model=model_identifier,
                error=str(e),
            )
    
    task.status = TaskStatus.COMPLETED
    task.completed_at = datetime.utcnow()
    await db.flush()
    
    await send_task_update(
        task_id=task.id,
        batch_id=batch.id,
        status=TaskStatus.COMPLETED,
        result={
            "models": models,
            "results": results_by_model,
        }
    )
    
    return results_by_model


async def execute_batch(
    batch_id: str,
    db_session_maker,
):
    async with db_session_maker() as db:
        result = await db.execute(
            select(EvaluationBatch).where(EvaluationBatch.id == batch_id)
        )
        batch = result.scalar_one_or_none()
        
        if not batch:
            return
        
        batch.status = TaskStatus.RUNNING
        await db.flush()
        await db.commit()
        
        result = await db.execute(
            select(EvaluationTask).where(EvaluationTask.batch_id == batch_id)
        )
        tasks = result.scalars().all()
        
        total_tasks = len(tasks)
        completed_tasks = 0
        
        await send_batch_update(
            batch_id=batch_id,
            status=TaskStatus.RUNNING,
            total_tasks=total_tasks,
            completed_tasks=0,
        )
        
        for task in tasks:
            try:
                await execute_task(task, batch, db)
                await db.commit()
                completed_tasks += 1
                
                await send_batch_update(
                    batch_id=batch_id,
                    status=TaskStatus.RUNNING,
                    total_tasks=total_tasks,
                    completed_tasks=completed_tasks,
                )
            except Exception as e:
                task.status = TaskStatus.FAILED
                task.error_message = str(e)
                await db.commit()
                
                await send_task_update(
                    task_id=task.id,
                    batch_id=batch_id,
                    status=TaskStatus.FAILED,
                    error=str(e),
                )
        
        batch.status = TaskStatus.COMPLETED
        batch.completed_at = datetime.utcnow()
        await db.commit()
        
        await send_batch_update(
            batch_id=batch_id,
            status=TaskStatus.COMPLETED,
            total_tasks=total_tasks,
            completed_tasks=completed_tasks,
        )
