"""
短期記憶模組 (Short-Term Memory)
基於 EvoAgentX 記憶架構，儲存當前 Session 的上下文。
"""
from collections import deque
from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, Field


class MemoryEntry(BaseModel):
    """記憶條目"""
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    agent_id: str
    role: str = ""
    content: Any
    metadata: dict = Field(default_factory=dict)


class ShortTermMemory:
    """
    短期記憶 (Session Context)
    
    特性：
    - 使用 deque 固定容量，自動淘汰最舊的記憶
    - 支援按 agent_id 篩選
    - Session 結束後清空
    """
    
    def __init__(self, max_entries: int = 100):
        self._max_entries = max_entries
        self._memory: deque[MemoryEntry] = deque(maxlen=max_entries)
    
    def store(self, agent_id: str, content: Any, role: str = "", metadata: Optional[dict] = None) -> MemoryEntry:
        """儲存一條記憶"""
        entry = MemoryEntry(
            agent_id=agent_id,
            role=role,
            content=content,
            metadata=metadata or {}
        )
        self._memory.append(entry)
        return entry
    
    def get_all(self) -> list[MemoryEntry]:
        """取得所有記憶"""
        return list(self._memory)
    
    def get_by_agent(self, agent_id: str) -> list[MemoryEntry]:
        """依 Agent ID 篩選記憶"""
        return [m for m in self._memory if m.agent_id == agent_id]
    
    def get_recent(self, n: int = 10) -> list[MemoryEntry]:
        """取得最近 N 條記憶"""
        items = list(self._memory)
        return items[-n:] if len(items) > n else items
    
    def get_context_string(self, n: int = 5) -> str:
        """取得最近記憶的純文字上下文 (供 LLM Prompt 使用)"""
        recent = self.get_recent(n)
        if not recent:
            return "(無歷史上下文)"
        
        lines = []
        for entry in recent:
            lines.append(f"[{entry.role or entry.agent_id}]: {entry.content}")
        return "\n".join(lines)
    
    def clear(self):
        """清空短期記憶"""
        self._memory.clear()
    
    @property
    def size(self) -> int:
        return len(self._memory)
    
    def __len__(self) -> int:
        return self.size
