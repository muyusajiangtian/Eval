from typing import List, Optional
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database import get_db
from app.models import ModelConfig
from app.schemas import ModelConfigRequest, ModelConfigResponse
from app.adapters.base import ModelAdapterRegistry

router = APIRouter(prefix="/config", tags=["config"])


@router.get("/models", response_model=List[ModelConfigResponse])
async def list_model_configs(
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelConfig).order_by(ModelConfig.created_at)
    )
    configs = result.scalars().all()
    
    return [
        ModelConfigResponse(
            id=c.id,
            provider=c.provider,
            model_name=c.model_name,
            base_url=c.base_url,
            is_enabled=c.is_enabled,
            created_at=c.created_at,
            updated_at=c.updated_at,
        )
        for c in configs
    ]


@router.post("/models", response_model=ModelConfigResponse)
async def create_model_config(
    request: ModelConfigRequest,
    db: AsyncSession = Depends(get_db),
):
    if request.provider not in ModelAdapterRegistry.list_providers():
        raise HTTPException(
            status_code=400, 
            detail=f"Unknown provider: {request.provider}. Available: {ModelAdapterRegistry.list_providers()}"
        )
    
    config_id = f"{request.provider}:{request.model_name}"
    
    result = await db.execute(
        select(ModelConfig).where(ModelConfig.id == config_id)
    )
    existing = result.scalar_one_or_none()
    
    if existing:
        raise HTTPException(
            status_code=400,
            detail=f"Model config already exists: {config_id}. Use PUT to update."
        )
    
    config = ModelConfig(
        id=config_id,
        provider=request.provider,
        model_name=request.model_name,
        api_key=request.api_key,
        base_url=request.base_url,
        is_enabled=request.is_enabled,
    )
    db.add(config)
    await db.commit()
    await db.refresh(config)
    
    return ModelConfigResponse(
        id=config.id,
        provider=config.provider,
        model_name=config.model_name,
        base_url=config.base_url,
        is_enabled=config.is_enabled,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


@router.put("/models/{config_id}", response_model=ModelConfigResponse)
async def update_model_config(
    config_id: str,
    request: ModelConfigRequest,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelConfig).where(ModelConfig.id == config_id)
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="Model config not found")
    
    config.provider = request.provider
    config.model_name = request.model_name
    if request.api_key is not None:
        config.api_key = request.api_key
    config.base_url = request.base_url
    config.is_enabled = request.is_enabled
    config.updated_at = datetime.utcnow()
    
    await db.commit()
    await db.refresh(config)
    
    return ModelConfigResponse(
        id=config.id,
        provider=config.provider,
        model_name=config.model_name,
        base_url=config.base_url,
        is_enabled=config.is_enabled,
        created_at=config.created_at,
        updated_at=config.updated_at,
    )


@router.delete("/models/{config_id}")
async def delete_model_config(
    config_id: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ModelConfig).where(ModelConfig.id == config_id)
    )
    config = result.scalar_one_or_none()
    
    if not config:
        raise HTTPException(status_code=404, detail="Model config not found")
    
    await db.delete(config)
    await db.commit()
    
    return {"message": "Model config deleted", "id": config_id}


@router.get("/providers")
async def list_available_providers():
    return {
        "providers": ModelAdapterRegistry.list_providers(),
    }
