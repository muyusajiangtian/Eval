import httpx
from typing import Optional, Dict, Any
from app.adapters.base import BaseAdapter, ModelAdapterRegistry
from app.config import get_settings

settings = get_settings()


class AnthropicAdapter(BaseAdapter):
    provider_name = "anthropic"
    
    def __init__(
        self, 
        api_key: Optional[str] = None, 
        base_url: Optional[str] = None, 
        model_name: Optional[str] = None
    ):
        super().__init__(
            api_key=api_key or settings.ANTHROPIC_API_KEY,
            base_url=base_url,
            model_name=model_name or settings.ANTHROPIC_MODEL
        )
    
    async def _generate_impl(self, prompt: str, **kwargs) -> str:
        base_url = self.base_url or "https://api.anthropic.com/v1"
        url = f"{base_url}/messages"
        
        headers = {
            "Content-Type": "application/json",
            "anthropic-version": "2023-06-01",
        }
        if self.api_key:
            headers["x-api-key"] = self.api_key
        
        payload = {
            "model": self.model_name,
            "messages": [{"role": "user", "content": prompt}],
            "max_tokens": kwargs.get("max_tokens", 1024),
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(url, json=payload, headers=headers)
            response.raise_for_status()
            data = response.json()
            return data["content"][0]["text"]


ModelAdapterRegistry.register("anthropic", AnthropicAdapter)
