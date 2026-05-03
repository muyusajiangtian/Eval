import enum
from datetime import datetime
from typing import Optional, List
from sqlalchemy import String, Text, DateTime, Enum, ForeignKey, Float, Integer, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


class TaskStatus(str, enum.Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"


class MetricType(str, enum.Enum):
    EXACT_MATCH = "exact_match"
    LLM_JUDGE = "llm_judge"


class EvaluationBatch(Base):
    __tablename__ = "evaluation_batches"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), default=TaskStatus.PENDING)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    tasks: Mapped[List["EvaluationTask"]] = relationship(
        "EvaluationTask", back_populates="batch", cascade="all, delete-orphan"
    )


class EvaluationTask(Base):
    __tablename__ = "evaluation_tasks"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(36), ForeignKey("evaluation_batches.id"))
    prompt: Mapped[str] = mapped_column(Text)
    expected_output: Mapped[str] = mapped_column(Text)
    models: Mapped[str] = mapped_column(JSON)
    metrics: Mapped[str] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    status: Mapped[TaskStatus] = mapped_column(Enum(TaskStatus), default=TaskStatus.PENDING)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    batch: Mapped["EvaluationBatch"] = relationship("EvaluationBatch", back_populates="tasks")
    results: Mapped[List["TaskResult"]] = relationship(
        "TaskResult", back_populates="task", cascade="all, delete-orphan"
    )


class TaskResult(Base):
    __tablename__ = "task_results"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    task_id: Mapped[str] = mapped_column(String(36), ForeignKey("evaluation_tasks.id"))
    model_name: Mapped[str] = mapped_column(String(100))
    generated_output: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    latency_ms: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    
    task: Mapped["EvaluationTask"] = relationship("EvaluationTask", back_populates="results")
    scores: Mapped[List["Score"]] = relationship(
        "Score", back_populates="result", cascade="all, delete-orphan"
    )


class Score(Base):
    __tablename__ = "scores"
    
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    result_id: Mapped[str] = mapped_column(String(36), ForeignKey("task_results.id"))
    metric_type: Mapped[MetricType] = mapped_column(Enum(MetricType))
    score: Mapped[float] = mapped_column(Float)
    justification: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    
    result: Mapped["TaskResult"] = relationship("TaskResult", back_populates="scores")


class ModelConfig(Base):
    __tablename__ = "model_configs"
    
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    provider: Mapped[str] = mapped_column(String(50))
    model_name: Mapped[str] = mapped_column(String(100))
    api_key: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    base_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    is_enabled: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
