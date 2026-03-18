"""
MetaGPT 虛擬軟體公司流程 (MetaGPT Pipeline)
實現「一行需求 → 完整交付物」的端到端自動化。

流程：
  需求輸入 → PM Agent → Architect Agent → Project Manager Agent
  → Developer Agent → QA Agent → Security Agent → 交付物

整合 DAG 路由器與記憶系統，遵循 system_instructions.md 原則。
"""
import sys
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

# 確保 project root 在 path 中
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from core.dag_router import DAGRouter
from core.memory.short_term import ShortTermMemory
from core.memory.long_term import LongTermMemory
from agents.role_agents import create_agent
from config.settings import get_config

console = Console()


class MetaGPTPipeline:
    """
    MetaGPT 虛擬軟體公司流程
    
    功能：
    1. 接收一行需求輸入
    2. 依 DAG 順序驅動各 Agent 執行
    3. 處理失敗回饋迴圈
    4. 記錄執行過程至短期/長期記憶
    5. 最終輸出完整交付物
    """
    
    def __init__(self):
        self._config = get_config()
        self._router = DAGRouter()
        self._short_memory = ShortTermMemory(
            max_entries=self._config.memory.short_term_max_entries
        )
        self._long_memory = LongTermMemory(
            storage_path=self._config.memory.long_term_storage_path
        )
        self._agents: dict = {}
        self._result: Optional[dict] = None
    
    def _get_or_create_agent(self, agent_id: str):
        """取得或建立 Agent (延遲初始化)"""
        if agent_id not in self._agents:
            self._agents[agent_id] = create_agent(agent_id)
        return self._agents[agent_id]
    
    def run(self, requirement: str) -> dict:
        """
        執行完整流程
        
        Args:
            requirement: 使用者需求 (一行描述)
        
        Returns:
            最終交付物 dict
        """
        console.print(Panel(
            f"[bold white]{requirement}[/bold white]",
            title="🚀 半自動軟體工程師 — 流程啟動",
            border_style="bright_cyan",
            padding=(1, 2)
        ))
        
        # 初始化
        self._router.reset()
        self._short_memory.clear()
        task_input = {"requirement": requirement}
        
        # 顯示 Pipeline
        self._router.print_pipeline()
        console.print()
        
        # 依 DAG 順序執行
        current_agent_id = self._router.get_next_agent()
        step = 0
        
        while current_agent_id is not None:
            step += 1
            console.rule(f"[bold cyan]Step {step}: {current_agent_id}[/bold cyan]")
            
            # 建立 Agent
            agent = self._get_or_create_agent(current_agent_id)
            
            # 執行 Agent
            result = agent.run(task_input)
            
            # 儲存至短期記憶
            self._short_memory.store(
                agent_id=current_agent_id,
                role=agent.name,
                content=result.get("data", result),
                metadata={"step": step, "status": result["status"]}
            )
            
            # 推進 DAG
            try:
                current_agent_id = self._router.advance(current_agent_id, result)
            except RuntimeError as e:
                # MAX_RETRIES 超過 → 流程終止
                console.print(f"[bold red]🛑 流程終止: {e}[/bold red]")
                return {
                    "status": "failure",
                    "error": str(e),
                    "execution_log": self._router.get_execution_log(),
                    "memory": [m.model_dump() for m in self._short_memory.get_all()]
                }
            
            # 更新下一個 Agent 的輸入
            if result["status"] == "success":
                task_input = result
            
            console.print()
        
        # === 流程完成 ===
        final_result = {
            "status": "success",
            "deliverable": result.get("data", {}),
            "execution_log": self._router.get_execution_log(),
            "steps_completed": step,
            "memory_entries": self._short_memory.size
        }
        
        # 儲存至長期記憶
        self._long_memory.store(
            entry_id=f"pipeline_{requirement[:30].replace(' ', '_')}",
            agent_id="pipeline",
            category="completed_pipeline",
            content=final_result,
            metadata={"requirement": requirement}
        )
        
        # 結果展示
        console.print(Panel(
            f"[bold green]✅ 流程完成！[/bold green]\n"
            f"步驟數: {step}\n"
            f"記憶條目: {self._short_memory.size}\n"
            f"最終狀態: {final_result['status']}",
            title="🏁 執行結果",
            border_style="green"
        ))
        
        self._result = final_result
        return final_result
    
    @property
    def last_result(self) -> Optional[dict]:
        return self._result
    
    @property
    def execution_log(self) -> list:
        return self._router.get_execution_log()
