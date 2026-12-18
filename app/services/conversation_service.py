# Conversation persistence will use the conversation models and repository in later milestones.
from typing import Any


class ConversationService:
    def list(self) -> list[dict[str, Any]]:
        return []

    def create(self) -> dict[str, Any]:
        return {"id": 1, "messages": [], "archived": False}
