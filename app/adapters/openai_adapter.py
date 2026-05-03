import httpx
from typing import Optional, Dict, Any
from app.adapters.base import BaseAdapter, ModelAdapterRegistry
from app.config import get_settings

settings = get_settings()


class OpenAIAdapter(BaseAdapter):
    provider_name = "openai"
    
    def __init__(
        self, 
        api_key: Optional[str] = None, 
        base_url: Optional[str] = None, 
        model_name: Optional[str] = None
    ):
        super().__init__(
            api_key=api_key or settings.OPENAI_API_KEY,
            base_url=base_url or settings.OPENAI_BASE_URL,
            model_name=model_name or settings.OPENAI_MODEL
        )
    
    async def _generate_impl(self, prompt: str, **kwargs) -> str:
        base_url = self.base_url or "https://api.openai.com/v1"
        url = f"{base_url}/chat/completions"
        
        headers = {
            "Content-Type": "application/json",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": kwargs.get("temperature", 0.7),
            "max_tokens": kwargs.get("max_tokens", 1024),
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]


ModelAdapterRegistry.register("openai", OpenAIAdapter)
