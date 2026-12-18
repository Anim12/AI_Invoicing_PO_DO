from abc import ABC, abstractmethod

from app.core.settings import settings


class LLMClient(ABC):
    @abstractmethod
    async def generate(self, prompt: str) -> str:
        raise NotImplementedError


class DeterministicFallbackClient(LLMClient):
    async def generate(self, prompt: str) -> str:
        return "Please review the generated draft; AI text generation is currently disabled."


def create_llm_client() -> LLMClient:
    # Providers can be added here while routes remain provider-agnostic.
    if not settings.ai_enabled:
        return DeterministicFallbackClient()
    return DeterministicFallbackClient()
