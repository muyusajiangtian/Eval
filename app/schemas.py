from typing import List, Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field

from app.models import TaskStatus, MetricType


class TaskSubmitItem(BaseModel):
    prompt: str
    expected_output: str
    models: List[str]
    metrics: List[str]


class TaskSubmitRequest(BaseModel):
    tasks: List[TaskSubmitItem]


class TaskSubmitResponse(BaseModel):
    batch_id: str
    total_tasks: int
    status: str = "accepted"


class ScoreResponse(BaseModel):
    id: str
    metric_type: str
    score: float
    justification: Optional[str] = None
    created_at: datetime
    
    class Config:
        from_attributes = True
        protected_namespaces = ()


class TaskResultResponse(BaseModel):
    id: str
    model_name: str = Field(..., validation_alias="model_name")
    generated_output: str
    latency_ms: Optional[float] = None
    created_at: datetime
    scores: List[ScoreResponse] = []
    
    class Config:
        from_attributes = True
        protected_namespaces = ()


class TaskResponse(BaseModel):
    id: str
    batch_id: str
    prompt: str
    expected_output: str
    models: List[str]
    metrics: List[str]
    status: TaskStatus
    created_at: datetime
    completed_at: Optional[datetime] = None
    error_message: Optional[str] = None
    results: List[TaskResultResponse] = []
    
    class Config:
        from_attributes = True
        use_enum_values = True


class BatchResponse(BaseModel):
    id: str
    created_at: datetime
    status: TaskStatus
    completed_at: Optional[datetime] = None
    tasks_count: int = 0
    
    class Config:
        from_attributes = True
        use_enum_values = True


class BatchDetailResponse(BaseModel):
    id: str
    created_at: datetime
    status: TaskStatus
    completed_at: Optional[datetime] = None
    tasks: List[TaskResponse] = []
    
    class Config:
        from_attributes = True
        use_enum_values = True


class ModelConfigRequest(BaseModel):
    provider: str
    model_name: str = Field(..., validation_alias="model_name")
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    is_enabled: bool = True
    
    class Config:
        protected_namespaces = ()


class ModelConfigResponse(BaseModel):
    id: str
    provider: str
    model_name: str = Field(..., validation_alias="model_name")
    base_url: Optional[str] = None
    is_enabled: bool
    created_at: datetime
    updated_at: datetime
    
    class Config:
        from_attributes = True
        protected_namespaces = ()


class DashboardStats(BaseModel):
    total_batches: int
    running_batches: int
    completed_batches: int
    total_tasks: int
    running_tasks: int
    completed_tasks: int
    model_stats: Dict[str, Dict[str, Any]] = Field(default={}, validation_alias="model_stats")
    
    class Config:
        protected_namespaces = ()
