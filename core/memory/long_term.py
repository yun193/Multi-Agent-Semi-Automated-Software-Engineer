"""
長期記憶模組 (Long-Term Memory)
基於 EvoAgentX 記憶架構，提供跨對話的持久化記憶能力。
"""
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Any, Optional
from pydantic import BaseModel, Field
from rich.console import Console

console = Console()


class LongTermEntry(BaseModel):
    """長期記憶條目"""
    id: str
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    agent_id: str
    category: str = "general"
    content: Any
    metadata: dict = Field(default_factory=dict)
    access_count: int = 0


class LongTermMemory:
    """
    長期記憶 (Persistent Store)
    
    特性：
    - JSON 檔案持久化
    - 支援分類（category）與搜尋
    - 跨對話記憶延續
    - 存取計數（用於後續演進優化）
    """
    
    def __init__(self, storage_path: Optional[str] = None):
        if storage_path is None:
            storage_path = str(
                Path(__file__).parent.parent.parent / "data" / "long_term_memory.json"
            )
        self._storage_path = Path(storage_path)
        self._entries: dict[str, LongTermEntry] = {}
        self._load()
    
    def _load(self):
        """從檔案載入記憶"""
        if self._storage_path.exists():
            try:
                with open(self._storage_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                for entry_data in data:
                    entry = LongTermEntry(**entry_data)
                    self._entries[entry.id] = entry
                console.print(f"[dim]💾 已載入 {len(self._entries)} 條長期記憶[/dim]")
            except (json.JSONDecodeError, Exception) as e:
                console.print(f"[yellow]⚠️ 長期記憶載入失敗: {e}。使用空白記憶。[/yellow]")
                self._entries = {}
    
    def _save(self):
        """持久化記憶到檔案"""
        self._storage_path.parent.mkdir(parents=True, exist_ok=True)
        data = [entry.model_dump() for entry in self._entries.values()]
        with open(self._storage_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def store(self, entry_id: str, agent_id: str, content: Any,
              category: str = "general", metadata: Optional[dict] = None) -> LongTermEntry:
        """儲存一條長期記憶"""
        entry = LongTermEntry(
            id=entry_id,
            agent_id=agent_id,
            category=category,
            content=content,
            metadata=metadata or {}
        )
        self._entries[entry_id] = entry
        self._save()
        return entry
    
    def retrieve(self, entry_id: str) -> Optional[LongTermEntry]:
        """依 ID 取得記憶"""
        entry = self._entries.get(entry_id)
        if entry:
            entry.access_count += 1
            self._save()
        return entry
    
    def search_by_category(self, category: str) -> list[LongTermEntry]:
        """依分類搜尋"""
        return [e for e in self._entries.values() if e.category == category]
    
    def search_by_agent(self, agent_id: str) -> list[LongTermEntry]:
        """依 Agent ID 搜尋"""
        return [e for e in self._entries.values() if e.agent_id == agent_id]
    
    def get_all(self) -> list[LongTermEntry]:
        """取得所有長期記憶"""
        return list(self._entries.values())
    
    def delete(self, entry_id: str) -> bool:
        """刪除一條記憶"""
        if entry_id in self._entries:
            del self._entries[entry_id]
            self._save()
            return True
        return False
    
    def clear(self):
        """清空所有長期記憶"""
        self._entries.clear()
        self._save()
    
    def search_by_keyword(self, keyword: str) -> list[LongTermEntry]:
        """依關鍵字在 content 中搜尋"""
        results = []
        keyword_lower = keyword.lower()
        for entry in self._entries.values():
            content_str = str(entry.content).lower()
            if keyword_lower in content_str:
                results.append(entry)
        return results
    
    def get_recent(self, n: int = 10) -> list[LongTermEntry]:
        """取得最近 N 筆記憶（按時間排序）"""
        sorted_entries = sorted(
            self._entries.values(),
            key=lambda e: e.timestamp,
            reverse=True
        )
        return sorted_entries[:n]
    
    def get_most_accessed(self, n: int = 5) -> list[LongTermEntry]:
        """取得存取次數最多的記憶"""
        sorted_entries = sorted(
            self._entries.values(),
            key=lambda e: e.access_count,
            reverse=True
        )
        return sorted_entries[:n]
    
    def get_statistics(self) -> dict:
        """記憶統計資訊"""
        if not self._entries:
            return {"total": 0, "categories": {}, "agents": {}}
        categories = {}
        agents = {}
        for entry in self._entries.values():
            categories[entry.category] = categories.get(entry.category, 0) + 1
            agents[entry.agent_id] = agents.get(entry.agent_id, 0) + 1
        return {
            "total": len(self._entries),
            "categories": categories,
            "agents": agents,
            "total_accesses": sum(e.access_count for e in self._entries.values())
        }
    
    def merge(self, other_path: str) -> int:
        """合併外部記憶檔案（跨對話記憶延續）"""
        try:
            other = Path(other_path)
            if not other.exists():
                return 0
            with open(other, "r", encoding="utf-8") as f:
                data = json.load(f)
            count = 0
            for entry_data in data:
                entry = LongTermEntry(**entry_data)
                if entry.id not in self._entries:
                    self._entries[entry.id] = entry
                    count += 1
            if count > 0:
                self._save()
            return count
        except Exception:
            return 0
    
    @property
    def size(self) -> int:
        return len(self._entries)

