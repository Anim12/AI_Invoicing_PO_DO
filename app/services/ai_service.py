from app.core.llm_connection import LLMClient


class AIService:
    def __init__(self, llm_client: LLMClient):
        self.llm_client = llm_client

    async def draft_language(self, document_type: str, notes: str | None = None):
        prompt = f"Draft non-financial wording for {document_type}. Notes: {notes or ''}"
        text = await self.llm_client.generate(prompt)
        return {"suggested_text": text, "authoritative_fields": []}
