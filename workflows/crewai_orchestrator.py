"""
CrewAI 精確控制編排器 (CrewAI Orchestrator)

功能（三框架之中層引擎）：
  1. 3 Crew 團隊分組協作
     - Crew 1（規劃）: PM Agent → Architect Agent
     - Crew 2（開發）: ProjectManager Agent → Developer Agent
     - Crew 3（品保）: QA Agent → Security Agent
  2. Pydantic 共享狀態管理 (PipelineState)
  3. 事件驅動 (Flows)
  4. 失敗回饋迴圈（Crew 3 失敗 → 回 Crew 2，最多 3 次）
  5. log_callback 支援（讓 UI 即時顯示日誌）

注意：Prompt 優化 + 記憶學習由 EvoAgentX 負責，不在此處理。
遵循 system_instructions.md 所有原則。
"""
import sys
import os
from pathlib import Path
from typing import Optional, Callable
from datetime import datetime
from enum import Enum

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from pydantic import BaseModel, Field
from rich.console import Console

from agents.role_agents import create_agent
from config.settings import get_config

console = Console()


# ============================================================
# Pydantic 共享狀態
# ============================================================

class FlowEvent(str, Enum):
    REQUIREMENT_ARRIVED = "requirement_arrived"
    PRD_COMPLETED = "prd_completed"
    DESIGN_COMPLETED = "design_completed"
    SPRINT_PLANNED = "sprint_planned"
    DEV_COMPLETED = "dev_completed"
    TEST_PASSED = "test_passed"
    TEST_FAILED = "test_failed"
    SECURITY_PASSED = "security_passed"
    SECURITY_FAILED = "security_failed"
    PIPELINE_COMPLETED = "pipeline_completed"


class PipelineState(BaseModel):
    requirement: str = ""
    prd: dict = Field(default_factory=dict)
    architecture: dict = Field(default_factory=dict)
    sprint_backlog: dict = Field(default_factory=dict)
    code_output: dict = Field(default_factory=dict)
    test_report: dict = Field(default_factory=dict)
    security_report: dict = Field(default_factory=dict)
    
    current_event: FlowEvent = FlowEvent.REQUIREMENT_ARRIVED
    events_history: list[dict] = Field(default_factory=list)
    started_at: str = ""
    completed_at: str = ""
    status: str = "pending"
    retry_count: int = 0
    max_retries: int = 3
    
    def emit_event(self, event: FlowEvent, data: Optional[dict] = None):
        self.current_event = event
        self.events_history.append({
            "event": event.value,
            "timestamp": datetime.now().isoformat(),
        })
    
    def can_retry(self) -> bool:
        return self.retry_count < self.max_retries


# ============================================================
# Crew 定義
# ============================================================

class CrewBase:
    def __init__(self, name: str, agent_ids: list[str], description: str,
                 log_callback: Optional[Callable] = None):
        self.name = name
        self.agent_ids = agent_ids
        self.description = description
        self._agents = {}
        self._log = log_callback or (lambda l, m: None)
    
    def _get_agent(self, agent_id: str):
        if agent_id not in self._agents:
            self._agents[agent_id] = create_agent(agent_id)
        return self._agents[agent_id]
    
    def execute(self, state: PipelineState) -> PipelineState:
        raise NotImplementedError


class PlanningCrew(CrewBase):
    """
    Crew 1: 規劃團隊（PM → Architect）
    
    PromptRefiner 和 MemoryLearning 由 EvoAgentX 負責，不在此處理。
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="Crew 1 (規劃)",
            agent_ids=["pm_agent", "architect_agent"],
            description="PM 需求分析 → Architect 架構設計",
            **kwargs
        )
    
    def execute(self, state: PipelineState) -> PipelineState:
        self._log("STAGE", "    Crew 1 — PM 需求分析 → Architect 架構設計")
        
        # PM Agent
        self._log("DIM", "      PM Agent — 呼叫 Gemini 產出 PRD")
        pm = self._get_agent("pm_agent")
        result = pm.run({"requirement": state.requirement, "data": {"output": {}}})
        if result["status"] != "success":
            err = result.get("error", result.get("data", {}).get("feedback", "未知錯誤"))
            self._log("ERROR", f"      ❌ PM Agent 失敗: {err}")
            state.status = "failure"
            state._error = f"PM Agent: {err}"
            return state
        state.prd = result.get("data", {}).get("output", {})
        state.emit_event(FlowEvent.PRD_COMPLETED)
        self._log("SUCCESS", f"      ✅ PRD: {state.prd.get('title', 'N/A')}")
        
        # Architect Agent
        self._log("DIM", "      Architect Agent — 呼叫 Gemini 設計架構")
        arch = self._get_agent("architect_agent")
        result = arch.run(result)
        if result["status"] != "success":
            err = result.get("error", result.get("data", {}).get("feedback", "未知錯誤"))
            self._log("ERROR", f"      ❌ Architect Agent 失敗: {err}")
            state.status = "failure"
            state._error = f"Architect Agent: {err}"
            return state
        state.architecture = result.get("data", {}).get("output", {})
        state.emit_event(FlowEvent.DESIGN_COMPLETED)
        self._log("SUCCESS", f"      ✅ 架構設計完成")
        
        return state


class DevelopmentCrew(CrewBase):
    """
    Crew 2: 開發團隊（ProjectManager → Developer）
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="Crew 2 (開發)",
            agent_ids=["project_manager_agent", "developer_agent"],
            description="任務拆解 → 程式碼生成",
            **kwargs
        )
    
    def execute(self, state: PipelineState, bug_report: Optional[dict] = None) -> PipelineState:
        self._log("STAGE", "    Crew 2 — 任務拆解 → 程式碼生成")
        
        # ProjectManager Agent
        self._log("DIM", "      ProjectManager — 任務拆解")
        pjm = self._get_agent("project_manager_agent")
        pjm_input = {"data": {"output": state.architecture}}
        result = pjm.run(pjm_input)
        if result["status"] != "success":
            err = result.get("error", result.get("data", {}).get("feedback", "未知錯誤"))
            self._log("ERROR", f"      ❌ ProjectManager 失敗: {err}")
            state.status = "failure"
            state._error = f"ProjectManager: {err}"
            return state
        state.sprint_backlog = result.get("data", {}).get("output", {})
        state.emit_event(FlowEvent.SPRINT_PLANNED)
        tasks_count = len(state.sprint_backlog.get("tasks", []))
        self._log("SUCCESS", f"      ✅ 任務數: {tasks_count}")
        
        # Developer Agent
        self._log("DIM", "      Developer — 逐檔程式碼生成")
        dev = self._get_agent("developer_agent")
        
        # 如果有 Bug 報告，注入到 backlog
        dev_input_data = state.sprint_backlog.copy() if isinstance(state.sprint_backlog, dict) else {}
        if bug_report:
            dev_input_data["_bug_report"] = bug_report
            self._log("WARN", f"      收到 {len(bug_report.get('issues', []))} 個 Bug，注入修復指令")
        
        result = dev.run({"data": {"output": dev_input_data}})
        if result["status"] != "success":
            err = result.get("error", result.get("data", {}).get("feedback", "未知錯誤"))
            self._log("ERROR", f"      ❌ Developer 失敗: {err}")
            state.status = "failure"
            state._error = f"Developer: {err}"
            return state
        
        state.code_output = result.get("data", {}).get("output", {})
        state.emit_event(FlowEvent.DEV_COMPLETED)
        
        files = state.code_output.get("files_created", [])
        failed = state.code_output.get("failed_files", [])
        self._log("SUCCESS", f"      ✅ 生成 {len(files)} 檔案 (失敗 {len(failed)})")
        
        return state


class QualityCrew(CrewBase):
    """
    Crew 3: 品保團隊（QA → Security）
    """
    
    def __init__(self, **kwargs):
        super().__init__(
            name="Crew 3 (品保)",
            agent_ids=["qa_agent", "security_agent"],
            description="QA 品質審查 → Security 安全掃描",
            **kwargs
        )
    
    def execute(self, state: PipelineState) -> PipelineState:
        self._log("STAGE", "    Crew 3 — QA 品質審查 → Security 安全掃描")
        
        # QA Agent
        self._log("DIM", "      QA Agent — 批次程式碼審查")
        qa = self._get_agent("qa_agent")
        result = qa.run({"data": {"output": state.code_output}})
        
        qa_output = result.get("data", {}).get("output", {})
        state.test_report = qa_output
        
        high_issues = [i for i in qa_output.get("issues", []) if i.get("severity") == "HIGH"]
        
        if result.get("status") != "success" and high_issues:
            state.emit_event(FlowEvent.TEST_FAILED)
            state.status = "test_failure"
            state.test_report["_high_issues"] = high_issues
            self._log("WARN", f"      ⚠ QA 發現 {len(high_issues)} 個 HIGH Bug")
            return state
        
        state.emit_event(FlowEvent.TEST_PASSED)
        score = qa_output.get("score", "N/A")
        self._log("SUCCESS", f"      ✅ QA 通過 (分數: {score})")
        
        # Security Agent
        self._log("DIM", "      Security Agent — 安全掃描")
        sec = self._get_agent("security_agent")
        result = sec.run({"data": result.get("data", {})})
        
        sec_output = result.get("data", {}).get("output", {})
        state.security_report = sec_output
        risk = sec_output.get("risk_level", "UNKNOWN")
        
        if risk in ("HIGH", "CRITICAL"):
            state.emit_event(FlowEvent.SECURITY_FAILED)
            state.status = "security_failure"
            self._log("WARN", f"      ⚠ 安全風險: {risk}")
            return state
        
        state.emit_event(FlowEvent.SECURITY_PASSED)
        self._log("SUCCESS", f"      ✅ 安全通過 (風險: {risk})")
        
        return state


# ============================================================
# CrewAI Flow 事件驅動編排器
# ============================================================

class CrewAIOrchestrator:
    """
    CrewAI 事件驅動編排器
    
    Flow: Crew 1 (規劃) → Crew 2 (開發) ← → Crew 3 (品保) (失敗回 Crew 2)
    """
    
    def __init__(self, log_callback: Optional[Callable] = None):
        self._log = log_callback or (lambda l, m: console.print(f"[{l}] {m}"))
        self._config = get_config()
        self._planning_crew = PlanningCrew(log_callback=self._log)
        self._development_crew = DevelopmentCrew(log_callback=self._log)
        self._quality_crew = QualityCrew(log_callback=self._log)
    
    def run(self, requirement: str) -> dict:
        """
        執行 CrewAI 事件驅動 Flow
        """
        self._log("INFO", f"    CrewAI: 3 Crew 團隊協作啟動")
        
        state = PipelineState(
            requirement=requirement,
            started_at=datetime.now().isoformat(),
            status="running"
        )
        state.emit_event(FlowEvent.REQUIREMENT_ARRIVED)
        
        # ━━━ Crew 1: 規劃 ━━━
        state = self._planning_crew.execute(state)
        if state.status == "failure":
            return self._build_result(state, "failure")
        
        # ━━━ Crew 2 ←→ Crew 3 回饋迴圈 ━━━
        bug_report = None
        
        while state.can_retry():
            # Crew 2: 開發
            state = self._development_crew.execute(state, bug_report=bug_report)
            if state.status == "failure":
                return self._build_result(state, "failure")
            
            # Crew 3: 品保
            state = self._quality_crew.execute(state)
            
            if state.status in ("test_failure", "security_failure"):
                state.retry_count += 1
                self._log("WARN", f"    ↺ 回饋迴圈 {state.retry_count}/{state.max_retries}: {state.status}")
                
                # 組裝 Bug 報告給 Developer
                if state.status == "test_failure":
                    bug_report = {
                        "attempt": state.retry_count,
                        "issues": state.test_report.get("_high_issues", []),
                        "instruction": "QA 發現 HIGH Bug，請修復。"
                    }
                else:
                    bug_report = {
                        "attempt": state.retry_count,
                        "issues": [{"file": "security", "severity": "HIGH",
                                    "description": f"安全風險: {state.security_report.get('risk_level', '?')}"}],
                        "instruction": "安全掃描發現漏洞，請修復。"
                    }
                
                state.status = "running"
                continue
            
            break
        
        if state.retry_count >= state.max_retries:
            self._log("WARN", f"    ⚠ 達到最大重試 {state.max_retries} 次")
        
        # ━━━ 完成 ━━━
        state.completed_at = datetime.now().isoformat()
        state.status = "success"
        state.emit_event(FlowEvent.PIPELINE_COMPLETED)
        
        result = self._build_result(state, "success")
        self._log("SUCCESS", f"    CrewAI 完成: {len(state.events_history)} 事件, {state.retry_count} 次重試")
        return result
    
    def _build_result(self, state: PipelineState, status: str) -> dict:
        result = {
            "status": status,
            "state": state.model_dump(),
            "events": state.events_history,
            "total_events": len(state.events_history),
            "retry_count": state.retry_count,
            "deliverable": {
                "prd": state.prd,
                "architecture": state.architecture,
                "code": state.code_output,
                "test_report": state.test_report,
                "security_report": state.security_report,
            }
        }
        # 傳遞錯誤訊息給上層
        if hasattr(state, '_error') and state._error:
            result["error"] = state._error
        return result
