"""
統一流水線 (Unified Pipeline)
全自動軟體工程師系統 v2

三框架整合架構：
  外層：EvoAgentX（Prompt 優化 + 記憶學習 + 自我演進迴圈）
  中層：CrewAI Orchestrator（3 Crew 團隊協作 + 失敗回饋）
  底層：SWE-Agent Debugger（沙盒語法測試 + LLM Patch + 驗證）

使用者只需輸入一行需求，系統自動完成所有工作。
遵循 system_instructions.md 所有原則。
"""
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Optional, Callable

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from rich.console import Console
console = Console()


class UnifiedPipeline:
    """
    統一流水線入口 — 串接 EvoAgentX + CrewAI + SWE-Agent。
    
    支援 log_callback(level, message) 讓 UI 即時顯示日誌。
    """
    
    def run(self, requirement: str, log_callback: Optional[Callable] = None,
            max_evo_iterations: int = 3, target_score: float = 0.85) -> dict:
        """
        執行全自動軟體工程流水線。
        
        Args:
            requirement: 使用者需求（一行描述）
            log_callback: UI 日誌回調 (level, message)
            max_evo_iterations: EvoAgentX 最大演進輪數
            target_score: 目標分數（達到即停止演進）
        """
        self._log = log_callback or (lambda level, msg: console.print(f"[{level}] {msg}"))
        start_time = datetime.now()
        
        self._log("INFO", f"需求：{requirement}")
        self._log("INFO", "━" * 50)
        
        try:
            # ━━━ ① 匿名化 ━━━
            self._log("STAGE", "① 匿名化 — 遮罩敏感資料")
            from core.security.anonymizer import Anonymizer
            anonymizer = Anonymizer()
            masked_req = anonymizer.mask(requirement)
            summary = anonymizer.get_mask_summary()
            self._log("SUCCESS", f"  遮罩 {summary['total_masked']} 項" if summary["total_masked"] > 0 else "  無需遮罩")
            
            # ━━━ ②③④⑤⑥⑦⑧ EvoAgentX 自我演進迴圈 ━━━
            self._log("STAGE", "② EvoAgentX 自我演進迴圈 — TextGrad + CrewAI + SWE-Agent")
            
            from workflows.evo_optimizer import EvoOptimizer
            evo = EvoOptimizer(
                max_iterations=max_evo_iterations,
                target_score=target_score,
                log_callback=self._log
            )
            
            # 執行演進迴圈（內部呼叫 CrewAI + SWE-Agent）
            evo_result = evo.evolve(
                requirement=masked_req,
                executor=self._crewai_swe_executor
            )
            
            # ━━━ ⑨ 完成 ━━━
            elapsed = round((datetime.now() - start_time).total_seconds(), 1)
            self._log("INFO", "━" * 50)
            
            status = evo_result.get("status", "unknown")
            best_score = evo_result.get("best_score", 0)
            iterations = evo_result.get("iterations", 0)
            converged = evo_result.get("converged", False)
            
            if status == "success":
                self._log("SUCCESS", f"✅ 全流程完成，耗時 {elapsed}s，演進 {iterations} 輪，分數 {best_score:.3f}")
            else:
                self._log("WARN", f"⚠ 流程完成但未達標，耗時 {elapsed}s，分數 {best_score:.3f}")
            
            # 提取最佳結果中的交付物
            best_result = evo_result.get("best_result", {})
            deliverable = best_result.get("deliverable", {})
            code_output = deliverable.get("code", {})
            
            # 取得 token 使用量
            try:
                from core.llm_client import LLMClient
                token_usage = LLMClient.get_instance().get_usage()
            except Exception:
                token_usage = {}
            
            return {
                "status": "success" if converged else "partial",
                "requirement": requirement,
                "elapsed_seconds": elapsed,
                "output_dir": code_output.get("output_dir", ""),
                "files_created": code_output.get("files_created", []),
                "security": deliverable.get("security_report", {}),
                "qa": deliverable.get("test_report", {}),
                "demo_output": best_result.get("demo_output", {}),
                "token_usage": token_usage,
                "evolution": {
                    "iterations": iterations,
                    "best_score": best_score,
                    "converged": converged,
                    "history": evo_result.get("evolution_history", []),
                },
                "final_prompt": evo_result.get("final_prompt", requirement),
            }
        
        except Exception as e:
            elapsed = round((datetime.now() - start_time).total_seconds(), 1)
            import traceback
            self._log("ERROR", f"💥 流水線錯誤: {e}")
            self._log("ERROR", f"堆疊: {traceback.format_exc()[-300:]}")
            return {"status": "failure", "error": str(e), "elapsed_seconds": elapsed}
    
    def _crewai_swe_executor(self, optimized_prompt: str) -> dict:
        """
        CrewAI + SWE-Agent 執行器。
        
        被 EvoAgentX 迴圈呼叫，每輪用優化後的 Prompt 重新執行。
        """
        # ━━━ CrewAI 3 Crew 協作 ━━━
        self._log("STAGE", "  ┌─ CrewAI Orchestrator — 3 Crew 團隊協作")
        
        from workflows.crewai_orchestrator import CrewAIOrchestrator
        orchestrator = CrewAIOrchestrator(log_callback=self._log)
        crew_result = orchestrator.run(optimized_prompt)
        
        if crew_result.get("status") == "failure":
            self._log("ERROR", f"  └─ CrewAI 失敗: {crew_result.get('error', '?')}")
            return crew_result
        
        self._log("SUCCESS", f"  └─ CrewAI 完成，事件 {crew_result.get('total_events', 0)} 個")
        
        # ━━━ SWE-Agent 沙盒除錯 ━━━
        self._log("STAGE", "  ┌─ SWE-Agent Debugger — 沙盒語法測試 + 自動修復")
        
        from workflows.swe_debugger import SWEDebugger
        debugger = SWEDebugger(log_callback=self._log)
        
        code_output = crew_result.get("deliverable", {}).get("code", {})
        output_dir = code_output.get("output_dir", "")
        
        if output_dir:
            swe_result = debugger.debug_output_dir(output_dir, code_output)
            
            fixed_count = swe_result.get("fixes_applied", 0)
            if fixed_count > 0:
                self._log("SUCCESS", f"  └─ SWE-Agent 修復 {fixed_count} 個 Bug")
            else:
                self._log("SUCCESS", f"  └─ SWE-Agent 無需修復")
            
            # ━━━ 執行產出程式（實機測試畫面） ━━━
            demo_result = debugger.run_demo(output_dir)
            crew_result["demo_output"] = demo_result
        else:
            self._log("DIM", "  └─ 無輸出目錄，跳過沙盒測試")
        
        return crew_result
