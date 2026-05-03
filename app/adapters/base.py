import asyncio
import time
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional
from app.config import get_settings

settings = get_settings()


class BaseAdapter(ABC):
    provider_name: str
    
    def __init__(self, api_key: Optional[str] = None, base_url: Optional[str] = None, model_name: Optional[str] = None):
        self.api_key = api_key
        self.base_url = base_url
        self.model_name = model_name
        self._semaphore = asyncio.Semaphore(settings.MAX_CONCURRENT_REQUESTS_PER_MODEL)
    
    @abstractmethod
    async def _generate_impl(self, prompt: str, **kwargs) -> str:
        pass
    
    async def generate(self, prompt: str, max_retries: Optional[int] = None, **kwargs) -> Dict[str, Any]:
        max_retries = max_retries or settings.MAX_RETRIES
        retries = 0
        last_error = None
        total_time = 0
        
        async with self._semaphore:
            while retries < max_retries:
                try:
                    start_time = time.perf_counter()
                    output = await self._generate_impl(prompt, **kwargs)
                    end_time = time.perf_counter()
                    total_time = (end_time - start_time) * 1000
                    
                    return {
                        "output": output,
                        "latency_ms": total_time,
                        "model": self.model_name,
                        "provider": self.provider_name,
                    }
                except Exception as e:
                    retries += 1
                    last_error = e
                    if retries < max_retries:
                        await asyncio.sleep(settings.RETRY_DELAY * retries)
            
            raise RuntimeError(f"Failed after {max_retries} retries. Last error: {str(last_error)}") from last_error


class ModelAdapterRegistry:
    _adapters: Dict[str, type] = {}
    
    @classmethod
    def register(cls, name: str, adapter_class: type):
        cls._adapters[name] = adapter_class
    
    @classmethod
    def get(cls, name: str) -> type:
        if name not in cls._adapters:
            raise ValueError(f"Unknown adapter: {name}. Available: {list(cls._adapters.keys())}")
        return cls._adapters[name]
    
    @classmethod
    def list_providers(cls) -> list:
        return list(cls._adapters.keys())
