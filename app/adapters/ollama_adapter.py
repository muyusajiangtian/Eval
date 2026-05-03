import httpx
from typing import Optional, Dict, Any
from app.adapters.base import BaseAdapter, ModelAdapterRegistry
from app.config import get_settings

settings = get_settings()


class OllamaAdapter(BaseAdapter):
    provider_name = "ollama"
    
    def __init__(
        self, 
        api_key: Optional[str] = None, 
        base_url: Optional[str] = None, 
        model_name: Optional[str] = None
    ):
        super().__init__(
            api_key=api_key,
            base_url=base_url or settings.OLLAMA_BASE_URL,
            model_name=model_name or settings.OLLAMA_MODEL
        )
    
    async def _generate_impl(self, prompt: str, **kwargs) -> str:
        base_url = self.base_url or "http://localhost:11434"
        url = f"{base_url}/api/generate"
        
        payload = {
            "model": self.model_name,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": kwargs.get("temperature", 0.7),
                "num_predict": kwargs.get("max_tokens", 1024),
            }
        }
        
        async with httpx.AsyncClient(timeout=120.0) as client:
            response = await client.post(url, json=payload)
            response.raise_for_status()
            data = response.json()
            return data.get("response", "")


ModelAdapterRegistry.register("ollama", OllamaAdapter)
