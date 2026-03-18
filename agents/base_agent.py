"""
Agent 基類 (Base Agent)
所有 Agent 皆以 Grok4.2 架構為核心建構，提供統一接口。
遵循 system_instructions.md：
- Agents 開發不可侵犯（自主決策權）
- Fail Fast 原則
- 明確錯誤處理
"""
from abc import ABC, abstractmethod
from typing import Any, Optional
from datetime import datetime, timezone
from rich.console import Console
from rich.panel import Panel

console = Console()


class BaseAgent(ABC):
    """
    Agent 基類
    
    所有角色 Agent 繼承此類，實現統一的 plan → execute → review 流程。
    每個 Agent 內部推論基於 Grok4.2 架構設計。
    """
    
    def __init__(self, agent_id: str, name: str, description: str = "",
                 responsibilities: Optional[list[str]] = None,
                 tools: Optional[list[str]] = None):
        self.agent_id = agent_id
        self.name = name
        self.description = description
        self.responsibilities = responsibilities or []
        self.tools = tools or []
        self._created_at = datetime.now(timezone.utc).isoformat()
        self._llm = None  # 延遲載入
    
    @property
    def llm(self):
        """延遲載入 LLM Client（需要時才初始化）"""
        if self._llm is None:
            try:
                from core.llm_client import LLMClient
                self._llm = LLMClient.get_instance()
            except Exception as e:
                console.print(f"[yellow]⚠ LLM Client 初始化失敗: {e}[/yellow]")
                self._llm = None
        return self._llm
    
    @abstractmethod
    def plan(self, task_input: dict) -> dict:
        """
        規劃階段 - 分析輸入並制定計劃
        
        Args:
            task_input: 上游 Agent 傳入的任務資料
        Returns:
            plan_result: {"status": "success"/"failure", "plan": ..., "data": ...}
        """
        pass
    
    @abstractmethod
    def execute(self, plan: dict) -> dict:
        """
        執行階段 - 根據計劃執行任務
        
        Args:
            plan: plan() 方法產生的計劃
        Returns:
            exec_result: {"status": "success"/"failure", "output": ..., "data": ...}
        """
        pass
    
    def review(self, execution_result: dict) -> dict:
        """
        審查階段 - 檢查執行結果品質 (可覆寫)
        
        Returns:
            review_result: {"status": "success"/"failure", "feedback": ..., "data": ...}
        """
        # 預設實作：檢查是否有 output
        if execution_result.get("status") == "failure":
            return {
                "status": "failure",
                "feedback": f"{self.name} 執行失敗",
                "data": execution_result
            }
        return {
            "status": "success",
            "feedback": f"{self.name} 審查通過",
            "data": execution_result
        }
    
    def run(self, task_input: dict) -> dict:
        """
        完整執行流程：plan → execute → review
        
        遵循 Fail Fast 原則：任一階段失敗立即返回錯誤。
        """
        self._log_start(task_input)
        
        # 1. Plan
        try:
            plan_result = self.plan(task_input)
            if plan_result.get("status") == "failure":
                self._log_failure("plan", plan_result)
                return {"status": "failure", "type": "plan_failure",
                        "agent": self.agent_id, "data": plan_result}
        except Exception as e:
            self._log_error("plan", e)
            return {"status": "failure", "type": "plan_error",
                    "agent": self.agent_id, "error": str(e)}
        
        # 2. Execute
        try:
            exec_result = self.execute(plan_result)
            if exec_result.get("status") == "failure":
                self._log_failure("execute", exec_result)
                return {"status": "failure", "type": "test_failure",
                        "agent": self.agent_id, "data": exec_result}
        except Exception as e:
            self._log_error("execute", e)
            return {"status": "failure", "type": "execution_error",
                    "agent": self.agent_id, "error": str(e)}
        
        # 3. Review
        try:
            review_result = self.review(exec_result)
            if review_result.get("status") == "failure":
                self._log_failure("review", review_result)
                return {"status": "failure", "type": "review_failure",
                        "agent": self.agent_id, "data": review_result}
        except Exception as e:
            self._log_error("review", e)
            return {"status": "failure", "type": "review_error",
                    "agent": self.agent_id, "error": str(e)}
        
        self._log_success(review_result)
        return {
            "status": "success",
            "agent": self.agent_id,
            "data": review_result.get("data", exec_result)
        }
    
    # === 日誌方法 ===
    def _log_start(self, task_input: dict):
        console.print(Panel(
            f"[bold]任務輸入:[/bold] {str(task_input)[:200]}...",
            title=f"🤖 {self.name} ({self.agent_id}) 開始執行",
            border_style="cyan"
        ))
    
    def _log_failure(self, phase: str, result: dict):
        console.print(f"[red]❌ {self.name} [{phase}] 失敗: {result.get('feedback', result)}[/red]")
    
    def _log_error(self, phase: str, error: Exception):
        console.print(f"[bold red]💥 {self.name} [{phase}] 異常: {error}[/bold red]")
    
    def _log_success(self, result: dict):
        console.print(f"[green]✅ {self.name} 完成[/green]")
    
    def __repr__(self):
        return f"<{self.__class__.__name__} id='{self.agent_id}' name='{self.name}'>"
