"""
DAG 路由引擎 (Directed Acyclic Graph Router)
基於 ChatDev MacNet 概念，規範 Agent 任務交接路徑，防止無窮迴圈。
"""
import yaml
from pathlib import Path
from typing import Optional
from rich.console import Console
from rich.table import Table

console = Console()


class DAGRouter:
    """
    有向無環圖路由器
    
    功能：
    1. 載入 agent_roles.yaml 定義的 pipeline 順序
    2. 按順序分派任務給各 Agent
    3. 處理回饋迴圈 (test_failure, security_alert, hitl_reject)
    4. 防止循環調用 (max_retry 保護)
    """
    
    MAX_RETRIES = 3  # 同一節點最大重試次數，防止無窮迴圈
    
    def __init__(self, roles_config_path: Optional[str] = None):
        if roles_config_path is None:
            roles_config_path = str(
                Path(__file__).parent.parent / "config" / "agent_roles.yaml"
            )
        
        self._config = self._load_config(roles_config_path)
        self._pipeline = self._config.get("dag_routing", {}).get("pipeline", [])
        self._feedback_loops = self._config.get("dag_routing", {}).get("feedback_loops", {})
        self._roles = self._config.get("roles", {})
        self._retry_counts: dict[str, int] = {}
        self._current_step = 0
        self._execution_log: list[dict] = []
    
    def _load_config(self, path: str) -> dict:
        """載入 YAML 配置"""
        config_path = Path(path)
        if not config_path.exists():
            raise FileNotFoundError(
                f"找不到角色配置檔: {path}。"
                f"請確認 config/agent_roles.yaml 存在。"
            )
        with open(config_path, "r", encoding="utf-8") as f:
            return yaml.safe_load(f)
    
    @property
    def pipeline(self) -> list[str]:
        """取得 pipeline 順序"""
        return self._pipeline.copy()
    
    @property
    def roles(self) -> dict:
        """取得角色定義"""
        return self._roles.copy()
    
    def get_role_info(self, role_id: str) -> dict:
        """取得特定角色資訊"""
        if role_id not in self._roles:
            raise ValueError(f"不存在的角色 ID: {role_id}。可用角色: {list(self._roles.keys())}")
        return self._roles[role_id]
    
    def get_next_agent(self) -> Optional[str]:
        """取得下一個待執行的 Agent"""
        if self._current_step >= len(self._pipeline):
            return None
        return self._pipeline[self._current_step]
    
    def advance(self, agent_id: str, result: dict) -> Optional[str]:
        """
        推進到下一個 Agent
        
        Args:
            agent_id: 當前完成的 Agent ID
            result: Agent 執行結果 {"status": "success"/"failure", "data": ..., "type": ...}
        
        Returns:
            下一個 Agent ID，或 None 表示流程結束
        """
        self._execution_log.append({
            "agent": agent_id,
            "status": result.get("status", "unknown"),
            "step": self._current_step
        })
        
        status = result.get("status", "success")
        failure_type = result.get("type", "")
        
        # 處理失敗回饋迴圈
        if status == "failure":
            return self._handle_feedback(agent_id, failure_type)
        
        # 正常推進
        self._current_step += 1
        self._retry_counts.clear()  # 成功則清除重試計數
        return self.get_next_agent()
    
    def _handle_feedback(self, agent_id: str, failure_type: str) -> Optional[str]:
        """處理失敗 → 回饋迴圈"""
        # 取得回饋目標
        feedback_key = failure_type or "default"
        feedback_route = self._feedback_loops.get(feedback_key, "")
        
        if feedback_route:
            target = feedback_route.split("->")[-1].strip()
        else:
            # 預設回退到上一步
            target = self._pipeline[max(0, self._current_step - 1)]
        
        # 重試保護
        self._retry_counts[target] = self._retry_counts.get(target, 0) + 1
        if self._retry_counts[target] > self.MAX_RETRIES:
            console.print(
                f"[bold red]⚠️ {target} 已達最大重試次數 ({self.MAX_RETRIES})，終止流程。[/bold red]"
            )
            raise RuntimeError(
                f"Agent {target} 超過最大重試次數 {self.MAX_RETRIES}，"
                f"疑似陷入無窮迴圈。請檢查失敗原因。"
            )
        
        # 回退到目標 Agent
        if target in self._pipeline:
            self._current_step = self._pipeline.index(target)
        
        console.print(f"[yellow]🔄 回饋迴圈: {agent_id} → {target} (重試 {self._retry_counts[target]}/{self.MAX_RETRIES})[/yellow]")
        return target
    
    def reset(self):
        """重設路由器狀態"""
        self._current_step = 0
        self._retry_counts.clear()
        self._execution_log.clear()
    
    def print_pipeline(self):
        """印出 Pipeline 流程表"""
        table = Table(title="DAG Pipeline 流程", show_header=True)
        table.add_column("#", style="cyan", width=4)
        table.add_column("Agent", style="green")
        table.add_column("角色", style="yellow")
        table.add_column("狀態", style="white")
        
        for i, agent_id in enumerate(self._pipeline):
            role = self._roles.get(agent_id, {})
            status = "→ 當前" if i == self._current_step else ("✅ 完成" if i < self._current_step else "⏳ 待執行")
            table.add_row(str(i + 1), agent_id, role.get("name", ""), status)
        
        console.print(table)
    
    def get_execution_log(self) -> list[dict]:
        """取得執行日誌"""
        return self._execution_log.copy()
