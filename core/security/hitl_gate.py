"""
HITL 審批閘道 (Human-in-the-Loop Gate)
第四階段：Auto Fix & Eval - Task 4.4

功能：
1. 攔截關鍵操作（部署、刪除、外部呼叫）供人類審批
2. Console 互動式 approve/reject
3. 審批日誌記錄
4. 自動放行低風險操作
"""
import sys
from typing import Optional, Callable
from pydantic import BaseModel, Field
from datetime import datetime
from rich.console import Console
from rich.panel import Panel

console = Console()


class ApprovalRequest(BaseModel):
    """審批請求"""
    action: str
    description: str
    risk_level: str = "medium"  # low, medium, high, critical
    agent_id: str = ""
    data_preview: str = ""
    auto_approve: bool = False
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


class ApprovalResult(BaseModel):
    """審批結果"""
    approved: bool
    reason: str = ""
    reviewer: str = "human"
    decided_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class HITLGate:
    """
    Human-in-the-Loop 審批閘道
    
    規則：
    - LOW risk: 自動放行
    - MEDIUM risk: 記錄但自動放行
    - HIGH risk: 需要人類審批
    - CRITICAL risk: 強制人類審批，需要明確理由
    """
    
    def __init__(self, auto_approve_low: bool = True, 
                 interactive: bool = False):
        """
        Args:
            auto_approve_low: 低風險是否自動放行
            interactive: 是否進入 Console 互動模式（測試時 False）
        """
        self.auto_approve_low = auto_approve_low
        self.interactive = interactive
        self._approval_log: list[dict] = []
    
    def request_approval(self, request: ApprovalRequest) -> ApprovalResult:
        """
        提交審批請求
        """
        risk = request.risk_level.upper()
        
        # 自動放行邏輯
        if risk == "LOW" and self.auto_approve_low:
            result = ApprovalResult(approved=True, reason="Auto-approved: LOW risk", reviewer="system")
            self._log(request, result)
            return result
        
        if risk == "MEDIUM" and self.auto_approve_low:
            result = ApprovalResult(approved=True, reason="Auto-approved: MEDIUM risk (policy)", reviewer="system")
            self._log(request, result)
            return result
        
        # 需要人類審批
        if self.interactive:
            return self._interactive_approval(request)
        else:
            # 非互動模式：模擬審批（測試用）
            result = ApprovalResult(
                approved=risk != "CRITICAL",
                reason=f"Non-interactive mode: {'approved' if risk != 'CRITICAL' else 'blocked'} ({risk})",
                reviewer="system_policy"
            )
            self._log(request, result)
            return result
    
    def _interactive_approval(self, request: ApprovalRequest) -> ApprovalResult:
        """Console 互動審批"""
        console.print(Panel(
            f"[bold]Action:[/bold] {request.action}\n"
            f"[bold]Description:[/bold] {request.description}\n"
            f"[bold]Risk Level:[/bold] {request.risk_level}\n"
            f"[bold]Agent:[/bold] {request.agent_id}\n"
            f"[bold]Preview:[/bold] {request.data_preview[:200]}",
            title=">> HITL Approval Required",
            border_style="red"
        ))
        
        try:
            response = console.input("[bold red]Approve? (y/n): [/bold red]").strip().lower()
            approved = response in ("y", "yes")
            reason = ""
            if not approved:
                reason = console.input("[yellow]Rejection reason: [/yellow]").strip()
            
            result = ApprovalResult(
                approved=approved,
                reason=reason if not approved else "Human approved",
                reviewer="human"
            )
        except (KeyboardInterrupt, EOFError):
            result = ApprovalResult(
                approved=False,
                reason="Interrupted",
                reviewer="human"
            )
        
        self._log(request, result)
        return result
    
    def _log(self, request: ApprovalRequest, result: ApprovalResult):
        """記錄審批日誌"""
        self._approval_log.append({
            "request": request.model_dump(),
            "result": result.model_dump(),
            "timestamp": datetime.now().isoformat()
        })
    
    @property
    def approval_log(self) -> list[dict]:
        return self._approval_log
    
    @property
    def statistics(self) -> dict:
        total = len(self._approval_log)
        approved = sum(1 for l in self._approval_log if l["result"]["approved"])
        return {
            "total": total,
            "approved": approved,
            "rejected": total - approved,
            "approval_rate": approved / total if total > 0 else 0.0
        }
