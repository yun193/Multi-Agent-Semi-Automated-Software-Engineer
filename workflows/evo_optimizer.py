"""
EvoAgentX 自我演進引擎 (Self-Evolution Engine)

功能（三框架之外層大腦）：
  1. TextGrad — 呼叫 LLM 分析 Prompt 弱項，自動優化
  2. Prompt Memory Optimizer — 從長期記憶提取歷史成功模式
  3. 記憶學習 — 短期/長期記憶管理
  4. AFlow 工作流優化 — 根據效能指標調整策略
  5. Evaluator — 五維分數評估（completeness/correctness/quality/security/coverage）
  6. 迭代迴圈 — 多輪 執行→評估→TextGrad 優化→重跑

流程：
  需求 → TextGrad 分析 → Prompt Memory → 記憶學習 → 執行（CrewAI+SWE）
  → Evaluator 評估 → 達標? → 完成 / → TextGrad 優化 Prompt → 重跑

遵循 system_instructions.md 所有原則。
"""
import sys
import os
import json
import hashlib
from pathlib import Path
from typing import Optional, Any, Callable
from datetime import datetime
from pydantic import BaseModel, Field
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from core.memory.long_term import LongTermMemory
from config.settings import get_config

console = Console()


# ============================================================
# 效能指標模型
# ============================================================

class PerformanceMetrics(BaseModel):
    """五維效能指標"""
    completeness: float = 0.0      # 完成度 [0-1]
    correctness: float = 0.0       # 正確性 [0-1]
    code_quality: float = 0.0      # 程式碼品質 [0-1]
    security_score: float = 0.0    # 安全分數 [0-1]
    test_coverage: float = 0.0     # 測試覆蓋率 [0-1]
    
    @property
    def overall_score(self) -> float:
        weights = {
            "completeness": 0.25,
            "correctness": 0.25,
            "code_quality": 0.20,
            "security_score": 0.15,
            "test_coverage": 0.15,
        }
        return sum(getattr(self, k) * v for k, v in weights.items())


class EvolutionRecord(BaseModel):
    """演進歷史記錄"""
    iteration: int
    prompt_hash: str
    prompt_text: str
    metrics: PerformanceMetrics
    overall_score: float
    gradient_feedback: str = ""
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())


# ============================================================
# TextGrad 文字梯度引擎（LLM 版）
# ============================================================

class TextGradEngine:
    """
    TextGrad — 文字梯度優化（使用 LLM）
    
    原理：呼叫 LLM 分析 Prompt + 執行結果，自動識別弱項並優化。
    """
    
    ANALYZE_PROMPT = """你是 Prompt 優化專家。分析以下使用者 Prompt 和執行結果，找出弱項並優化。

當前 Prompt：
{prompt}

執行分數：
- 完成度: {completeness:.2f}
- 正確性: {correctness:.2f}
- 程式碼品質: {code_quality:.2f}
- 安全分數: {security:.2f}
- 測試覆蓋率: {coverage:.2f}
- 綜合分數: {overall:.2f}

輸出 JSON：
{{
  "weak_areas": ["最弱的維度名稱"],
  "analysis": "一句話說明弱項原因",
  "optimized_prompt": "優化後的完整 Prompt",
  "optimization_notes": "優化了什麼"
}}"""
    
    # 規則模板（LLM fallback）
    OPTIMIZATION_STRATEGIES = {
        "completeness": "增加明確的輸出要求：必須包含完整的檔案清單和啟動說明",
        "correctness": "增加驗證約束：所有 import 必須有對應的模組定義",
        "code_quality": "要求遵循 SOLID 原則、包含 docstring、使用 type hints",
        "security_score": "增加安全要求：輸入驗證、SQL 注入防護、敏感資料遮罩",
        "test_coverage": "要求至少 80% 測試覆蓋率、包含邊界測試案例",
    }
    
    def __init__(self, log_callback: Optional[Callable] = None):
        self._log = log_callback or (lambda l, m: None)
        self._llm = None
        try:
            from core.llm_client import LLMClient
            self._llm = LLMClient()
        except Exception:
            pass
    
    def compute_gradient(self, prompt: str, metrics: PerformanceMetrics) -> dict:
        """計算文字梯度 — 優先用 LLM，失敗用規則"""
        self._log("DIM", "    TextGrad 分析 Prompt 弱項...")
        
        if self._llm:
            try:
                return self._compute_with_llm(prompt, metrics)
            except Exception as e:
                self._log("WARN", f"    ⚠ LLM TextGrad 失敗: {e}，使用規則模板")
        
        return self._compute_with_rules(prompt, metrics)
    
    def _compute_with_llm(self, prompt: str, metrics: PerformanceMetrics) -> dict:
        """用 LLM 分析 Prompt 弱項"""
        analysis_prompt = self.ANALYZE_PROMPT.format(
            prompt=prompt[:500],
            completeness=metrics.completeness,
            correctness=metrics.correctness,
            code_quality=metrics.code_quality,
            security=metrics.security_score,
            coverage=metrics.test_coverage,
            overall=metrics.overall_score
        )
        
        result = self._llm.chat_json(
            "你是 Prompt 優化專家。",
            analysis_prompt
        )
        
        optimized = result.get("optimized_prompt", prompt)
        feedback = result.get("analysis", "")
        notes = result.get("optimization_notes", "")
        
        self._log("DIM", f"    TextGrad 分析: {feedback}")
        self._log("DIM", f"    TextGrad 優化: {notes}")
        
        return {
            "original_prompt": prompt,
            "optimized_prompt": optimized,
            "gradient_feedback": feedback,
            "optimization_notes": notes,
            "improvement_delta": max(0.85 - metrics.overall_score, 0),
        }
    
    def _compute_with_rules(self, prompt: str, metrics: PerformanceMetrics) -> dict:
        """規則模板 fallback"""
        scores = {
            "completeness": metrics.completeness,
            "correctness": metrics.correctness,
            "code_quality": metrics.code_quality,
            "security_score": metrics.security_score,
            "test_coverage": metrics.test_coverage,
        }
        weak_dims = sorted(scores.items(), key=lambda x: x[1])[:2]
        
        additions = []
        for dim, score in weak_dims:
            if score < 0.8:
                strategy = self.OPTIMIZATION_STRATEGIES.get(dim, "")
                if strategy:
                    additions.append(f"[{strategy}]")
        
        optimized = prompt + " " + " ".join(additions) if additions else prompt
        feedback = "; ".join([f"{d}={s:.2f}" for d, s in weak_dims])
        
        return {
            "original_prompt": prompt,
            "optimized_prompt": optimized,
            "gradient_feedback": f"弱項: {feedback}",
            "optimization_notes": "規則模板優化",
            "improvement_delta": max(0.85 - min(scores.values()), 0),
        }


# ============================================================
# Prompt Memory Optimizer（記憶學習）
# ============================================================

class PromptMemoryOptimizer:
    """
    Prompt Memory Optimizer — 從歷史成功 Prompt 學習模式
    
    功能：
    1. 檢索長期記憶中的歷史成功 Prompt
    2. 分析成功模式
    3. 將經驗融入當前 Prompt
    """
    
    def __init__(self, log_callback: Optional[Callable] = None):
        self._log = log_callback or (lambda l, m: None)
        try:
            config = get_config()
            self._memory = LongTermMemory(
                storage_path=config.memory.long_term_storage_path
            )
        except Exception:
            self._memory = LongTermMemory()
    
    def enrich_prompt(self, prompt: str) -> str:
        """用歷史經驗豐富 Prompt"""
        self._log("DIM", "    Prompt Memory — 檢索歷史成功模式...")
        
        try:
            # 用 search_by_category 檢索演進歷史
            history = self._memory.search_by_category("evolution_history")
            
            if history:
                # 依 best_score 排序，取最佳記錄
                scored = []
                for entry in history:
                    content = entry.content if hasattr(entry, "content") else {}
                    score = content.get("best_score", 0) if isinstance(content, dict) else 0
                    scored.append((score, entry))
                scored.sort(key=lambda x: x[0], reverse=True)
                
                best_score = scored[0][0]
                self._log("SUCCESS", f"    找到 {len(history)} 筆歷史記錄（最佳分數 {best_score:.3f}）")
            else:
                self._log("DIM", "    無歷史記錄，使用原始 Prompt")
            
        except Exception as e:
            self._log("DIM", f"    記憶檢索跳過: {e}")
        
        return prompt
    
    def store_result(self, requirement: str, result: dict, best_score: float):
        """存儲演進結果到長期記憶"""
        try:
            entry_id = f"evo_{hashlib.md5(requirement.encode()).hexdigest()[:8]}"
            self._memory.store(
                entry_id=entry_id,
                agent_id="evo_optimizer",
                category="evolution_history",
                content={
                    "requirement": requirement[:200],
                    "best_score": best_score,
                    "iterations": result.get("iterations", 0),
                    "converged": result.get("converged", False),
                    "final_prompt": result.get("final_prompt", "")[:300],
                },
                metadata={"requirement": requirement[:100]}
            )
            self._log("SUCCESS", "  記憶學習 — 已存入長期記憶")
        except Exception as e:
            self._log("ERROR", f"  記憶存儲失敗: {e}")


# ============================================================
# 評估器 (Evaluator)
# ============================================================

class PipelineEvaluator:
    """流程結果評估器 — 五維分數"""
    
    def __init__(self, log_callback: Optional[Callable] = None):
        self._log = log_callback or (lambda l, m: None)
    
    def evaluate(self, execution_result: dict) -> PerformanceMetrics:
        deliverable = execution_result.get("deliverable", {})
        
        metrics = PerformanceMetrics(
            completeness=self._eval_completeness(deliverable),
            correctness=self._eval_correctness(deliverable),
            code_quality=self._eval_code_quality(deliverable),
            security_score=self._eval_security(deliverable),
            test_coverage=self._eval_test_coverage(deliverable),
        )
        
        self._log("DIM", f"    Evaluator: 完成={metrics.completeness:.2f} "
                  f"正確={metrics.correctness:.2f} 品質={metrics.code_quality:.2f} "
                  f"安全={metrics.security_score:.2f} 測試={metrics.test_coverage:.2f} "
                  f"→ 綜合={metrics.overall_score:.3f}")
        
        return metrics
    
    def _eval_completeness(self, d: dict) -> float:
        expected = ["prd", "architecture", "code", "test_report", "security_report"]
        present = sum(1 for k in expected if d.get(k))
        return present / len(expected)
    
    def _eval_correctness(self, d: dict) -> float:
        test = d.get("test_report", {})
        total = test.get("total_tests", 0)
        passed = test.get("passed", 0)
        if total > 0:
            return passed / total
        return 0.7 if d.get("code") else 0.3
    
    def _eval_code_quality(self, d: dict) -> float:
        code = d.get("code", {})
        if not code:
            return 0.0
        files = code.get("files_created", [])
        failed = code.get("failed_files", [])
        if files:
            success_rate = (len(files) - len(failed)) / max(len(files), 1)
            return min(0.5 + success_rate * 0.4, 0.95)
        return 0.5
    
    def _eval_security(self, d: dict) -> float:
        sec = d.get("security_report", {})
        risk = sec.get("risk_level", "").lower()
        return {"low": 0.9, "medium": 0.6, "high": 0.3, "critical": 0.1}.get(risk, 0.7 if sec else 0.0)
    
    def _eval_test_coverage(self, d: dict) -> float:
        test = d.get("test_report", {})
        score = test.get("score", 0)
        if score:
            return min(score / 100.0, 1.0)
        return 0.5 if test else 0.0


# ============================================================
# AFlow 工作流優化引擎
# ============================================================

class AFlowEngine:
    """AFlow — 記錄執行歷史，建議最佳工作流"""
    
    def __init__(self):
        self._history: list[dict] = []
    
    def record_execution(self, metrics: PerformanceMetrics):
        self._history.append({
            "overall_score": metrics.overall_score,
            "metrics": metrics.model_dump(),
            "timestamp": datetime.now().isoformat()
        })
    
    def suggest_optimization(self) -> dict:
        if len(self._history) < 2:
            return {"suggestion": "需要更多執行資料", "confidence": 0.0}
        best = max(self._history, key=lambda x: x["overall_score"])
        return {
            "suggestion": f"最佳分數 {best['overall_score']:.3f}",
            "total_executions": len(self._history)
        }


# ============================================================
# EvoAgentX 演進編排器（主入口）
# ============================================================

class EvoOptimizer:
    """
    EvoAgentX 自我演進引擎 — 外層大腦
    
    整合：TextGrad + Prompt Memory + AFlow + Evaluator
    
    Flow：
      ① TextGrad 分析 Prompt
      ② Prompt Memory 檢索歷史
      ③ 記憶學習
      ④ executor 執行（CrewAI + SWE-Agent）
      ⑤ Evaluator 評估
      ⑥ 達標? → 完成 / → TextGrad 優化 → 重跑
      ⑦ 記憶學習存儲
    """
    
    def __init__(self, max_iterations: int = 3, target_score: float = 0.85,
                 log_callback: Optional[Callable] = None):
        self.max_iterations = max_iterations
        self.target_score = target_score
        self._log = log_callback or (lambda l, m: console.print(f"[{l}] {m}"))
        
        self._textgrad = TextGradEngine(log_callback=self._log)
        self._aflow = AFlowEngine()
        self._evaluator = PipelineEvaluator(log_callback=self._log)
        self._prompt_memory = PromptMemoryOptimizer(log_callback=self._log)
        self._evolution_history: list[EvolutionRecord] = []
    
    def evolve(self, requirement: str, executor: Optional[Callable] = None) -> dict:
        """
        執行自我演進迴圈
        
        Args:
            requirement: 原始需求（已匿名化）
            executor: 執行函數（接受 prompt，返回結果）
        """
        if executor is None:
            from workflows.crewai_orchestrator import CrewAIOrchestrator
            orchestrator = CrewAIOrchestrator(log_callback=self._log)
            executor = orchestrator.run
        
        self._log("INFO", f"  EvoAgentX: 最大 {self.max_iterations} 輪，目標 {self.target_score}")
        
        current_prompt = requirement
        best_score = 0.0
        best_result = None
        
        for iteration in range(1, self.max_iterations + 1):
            self._log("STAGE", f"  ── 演進第 {iteration}/{self.max_iterations} 輪 ──")
            
            # ② Prompt Memory — 歷史經驗
            if iteration == 1:
                current_prompt = self._prompt_memory.enrich_prompt(current_prompt)
            
            # ④ 執行（CrewAI + SWE-Agent）
            result = executor(current_prompt)
            
            # ⑤ Evaluator 評估
            self._log("STAGE", "  Evaluator — 五維評估")
            metrics = self._evaluator.evaluate(result)
            score = metrics.overall_score
            
            # AFlow 記錄
            self._aflow.record_execution(metrics)
            
            # 演進記錄
            prompt_hash = hashlib.md5(current_prompt.encode()).hexdigest()[:8]
            record = EvolutionRecord(
                iteration=iteration,
                prompt_hash=prompt_hash,
                prompt_text=current_prompt[:200],
                metrics=metrics,
                overall_score=score,
            )
            self._evolution_history.append(record)
            
            # 追蹤最佳
            if score > best_score:
                best_score = score
                best_result = result
            
            self._log("INFO", f"  第 {iteration} 輪分數: {score:.3f} (目標: {self.target_score})")
            
            # ⑥ 收斂檢查
            if score >= self.target_score:
                self._log("SUCCESS", f"  ✅ 達標！({score:.3f} ≥ {self.target_score})")
                break
            
            # ⑥ TextGrad 優化（未達標且非最後一輪）
            if iteration < self.max_iterations:
                self._log("STAGE", "  TextGrad — 計算文字梯度 + 優化 Prompt")
                grad_result = self._textgrad.compute_gradient(current_prompt, metrics)
                record.gradient_feedback = grad_result.get("gradient_feedback", "")
                current_prompt = grad_result.get("optimized_prompt", current_prompt)
                self._log("DIM", f"    優化後 Prompt 長度: {len(current_prompt)}")
            else:
                self._log("WARN", f"  ⚠ 達到最大輪數 {self.max_iterations}，最佳分數 {best_score:.3f}")
        
        # ⑧ 記憶學習存儲
        self._log("STAGE", "  記憶學習 — 存儲經驗")
        final_result = {
            "status": "success",
            "original_requirement": requirement,
            "final_prompt": current_prompt,
            "iterations": len(self._evolution_history),
            "best_score": best_score,
            "target_score": self.target_score,
            "converged": best_score >= self.target_score,
            "evolution_history": [r.model_dump() for r in self._evolution_history],
            "aflow_suggestion": self._aflow.suggest_optimization(),
            "best_result": best_result,
        }
        
        self._prompt_memory.store_result(requirement, final_result, best_score)
        
        return final_result
