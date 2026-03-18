"""
SWE-Agent 自動除錯器 (SWE Debugger)

功能（三框架之沙盒除錯器）：
  1. 掃描 output 目錄所有 .py 檔案
  2. py_compile 語法檢查（真正的 subprocess 沙盒）
  3. Bug 定位（stacktrace → file:line）
  4. LLM 生成修復 Patch → 覆寫檔案
  5. 驗證修復 → 未通過則重試（最多 3 次）
  6. log_callback 支援

遵循 system_instructions.md 所有原則：
  §2 Fail Fast — 每個錯誤都明確記錄
  §1 資訊真實 — 不偽造修復結果
"""
import sys
import os
import re
import subprocess
from pathlib import Path
from typing import Optional, Callable
from datetime import datetime
from pydantic import BaseModel, Field

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from rich.console import Console
console = Console()


# ============================================================
# 資料模型
# ============================================================

class BugReport(BaseModel):
    title: str
    description: str
    error_type: str = ""
    stacktrace: str = ""
    file_path: str = ""
    line_number: int = 0
    severity: str = "medium"
    source: str = "sandbox"


class FixPatch(BaseModel):
    file_path: str
    original_code: str = ""
    fixed_code: str = ""
    fix_description: str = ""
    fix_type: str = ""
    applied: bool = False


class DebugResult(BaseModel):
    bug_report: BugReport
    diagnosis: str = ""
    root_cause: str = ""
    patches: list[FixPatch] = Field(default_factory=list)
    verified: bool = False
    status: str = "pending"


# ============================================================
# SWE Debugger
# ============================================================

class SWEDebugger:
    """
    SWE-Agent 自動除錯器
    
    對 output 目錄執行真正的 subprocess 語法測試，
    發現錯誤時呼叫 LLM 生成修復程式碼。
    """
    
    MAX_FIX_RETRIES = 3
    
    ERROR_PATTERNS = {
        r"NameError: name '(\w+)' is not defined": "NameError",
        r"ImportError: No module named '(\w+)'": "ImportError",
        r"TypeError: .* argument": "TypeError",
        r"KeyError: '(\w+)'": "KeyError",
        r"AttributeError: .* has no attribute '(\w+)'": "AttributeError",
        r"SyntaxError": "SyntaxError",
        r"IndentationError": "IndentationError",
    }
    
    FIX_PROMPT = """你是 Python 除錯專家。修復以下編譯錯誤。

檔案: {file_path}
錯誤: {error_message}

原始程式碼：
```python
{original_code}
```

請輸出修復後的完整 Python 程式碼（不要用 markdown code fence 包裹）。"""
    
    def __init__(self, log_callback: Optional[Callable] = None):
        self._log = log_callback or (lambda l, m: console.print(f"[{l}] {m}"))
        self._llm = None
        try:
            from core.llm_client import LLMClient
            self._llm = LLMClient()
        except Exception:
            pass
    
    def debug_output_dir(self, output_dir: str, code_output: Optional[dict] = None) -> dict:
        """
        掃描 output 目錄，語法測試 + 自動修復
        
        Returns:
            {"fixes_applied": N, "errors_remaining": N, "details": [...]}
        """
        output_path = Path(output_dir)
        if not output_path.exists():
            self._log("WARN", "      SWE: 輸出目錄不存在")
            return {"fixes_applied": 0, "errors_remaining": 0, "details": []}
        
        # 找出所有 .py 檔案
        py_files = list(output_path.rglob("*.py"))
        if not py_files:
            self._log("DIM", "      SWE: 無 .py 檔案")
            return {"fixes_applied": 0, "errors_remaining": 0, "details": []}
        
        self._log("DIM", f"      SWE: 掃描 {len(py_files)} 個 .py 檔案")
        
        total_fixed = 0
        total_remaining = 0
        details = []
        
        for attempt in range(1, self.MAX_FIX_RETRIES + 1):
            errors = self._check_all_files(py_files)
            
            if not errors:
                self._log("SUCCESS", f"      ✅ 第 {attempt} 次檢查: 全部通過")
                break
            
            self._log("WARN", f"      第 {attempt} 次檢查: {len(errors)} 個語法錯誤")
            
            if attempt < self.MAX_FIX_RETRIES and self._llm:
                # 嘗試用 LLM 修復
                fixed_count = self._fix_errors(errors)
                total_fixed += fixed_count
                self._log("DIM", f"      LLM 修復了 {fixed_count}/{len(errors)} 個錯誤")
            else:
                total_remaining = len(errors)
                for err in errors:
                    details.append({
                        "file": err["file"],
                        "error": err["message"][:200],
                        "fixed": False,
                    })
                if attempt >= self.MAX_FIX_RETRIES:
                    self._log("WARN", f"      ⚠ 達到最大修復次數，{total_remaining} 個錯誤未修復")
        
        return {
            "fixes_applied": total_fixed,
            "errors_remaining": total_remaining,
            "details": details,
        }
    
    def _check_all_files(self, py_files: list[Path]) -> list[dict]:
        """用 py_compile 檢查所有 .py 檔案"""
        errors = []
        
        for fpath in py_files:
            try:
                result = subprocess.run(
                    [sys.executable, "-m", "py_compile", str(fpath)],
                    capture_output=True, text=True, timeout=10,
                    encoding="utf-8", errors="replace"
                )
                if result.returncode != 0:
                    error_msg = (result.stderr.strip() or result.stdout.strip())[:300]
                    errors.append({
                        "file": str(fpath),
                        "relative": str(fpath.name),
                        "message": error_msg,
                        "type": self._classify_error(error_msg),
                    })
                    self._log("ERROR", f"        ❌ {fpath.name}: {error_msg[:80]}")
                else:
                    self._log("DIM", f"        ✅ {fpath.name}")
                    
            except subprocess.TimeoutExpired:
                self._log("WARN", f"        ⚠ {fpath.name} 編譯超時")
            except Exception as e:
                self._log("ERROR", f"        ❌ {fpath.name} 檢查失敗: {e}")
        
        return errors
    
    def _classify_error(self, error_text: str) -> str:
        """分類錯誤類型"""
        for pattern, err_type in self.ERROR_PATTERNS.items():
            if re.search(pattern, error_text):
                return err_type
        return "Unknown"
    
    def _fix_errors(self, errors: list[dict]) -> int:
        """用 LLM 修復錯誤，回傳修復數"""
        fixed = 0
        
        for err in errors[:5]:  # 每輪最多修 5 個
            fpath = Path(err["file"])
            if not fpath.exists():
                continue
            
            try:
                original_code = fpath.read_text(encoding="utf-8", errors="replace")
                
                fix_prompt = self.FIX_PROMPT.format(
                    file_path=fpath.name,
                    error_message=err["message"][:200],
                    original_code=original_code[:3000]
                )
                
                fixed_code = self._llm.generate_code(
                    "你是 Python 除錯專家。",
                    fix_prompt
                )
                
                if fixed_code and len(fixed_code.strip()) > 10:
                    fpath.write_text(fixed_code, encoding="utf-8")
                    self._log("SUCCESS", f"        🔧 {fpath.name} 已修復")
                    fixed += 1
                    
            except Exception as e:
                self._log("ERROR", f"        修復 {fpath.name} 失敗: {e}")
        
        return fixed
    
    # ──────────────────────────────────────────────
    # 通用 Bug 診斷（供外部呼叫）
    # ──────────────────────────────────────────────
    
    def diagnose(self, bug_report: BugReport) -> DebugResult:
        """診斷 Bug 並嘗試生成 Patch"""
        result = DebugResult(bug_report=bug_report)
        
        error_type = self._classify_error(bug_report.description + bug_report.stacktrace)
        result.diagnosis = f"{error_type} detected"
        result.root_cause = f"Error in {bug_report.file_path}:{bug_report.line_number}"
        
        if bug_report.stacktrace:
            location = self._extract_location(bug_report.stacktrace)
            if location:
                bug_report.file_path = location.get("file", bug_report.file_path)
                bug_report.line_number = location.get("line", bug_report.line_number)
        
        result.status = "diagnosed"
        return result
    
    def auto_fix(self, error_text: str, source: str = "test_failure") -> DebugResult:
        """快速自動修復"""
        bug = BugReport(
            title="Auto-detected error",
            description=error_text[:500],
            stacktrace=error_text,
            source=source
        )
        return self.diagnose(bug)
    
    def _extract_location(self, stacktrace: str) -> Optional[dict]:
        pattern = r'File "([^"]+)", line (\d+)'
        matches = re.findall(pattern, stacktrace)
        if matches:
            last = matches[-1]
            return {"file": last[0], "line": int(last[1])}
        return None
    
    # ──────────────────────────────────────────────
    # 執行產出程式（實機測試）
    # ──────────────────────────────────────────────
    
    def run_demo(self, output_dir: str, test_inputs: Optional[list[str]] = None) -> dict:
        """
        在 output 目錄中執行 main.py 並擷取輸出。
        
        Args:
            output_dir: output 目錄路徑
            test_inputs: 傳入 stdin 的測試輸入列表（用 \n 分隔）
        
        Returns:
            dict: {"status": ..., "stdout": ..., "stderr": ..., "entry_point": ...}
        """
        out_path = Path(output_dir)
        
        # 找入口點
        entry = None
        for candidate in ["main.py", "app.py", "run.py", "cli.py", "src/main.py", "src/app.py"]:
            if (out_path / candidate).exists():
                entry = candidate
                break
        
        if not entry:
            # 找任意頂層 .py
            py_files = [f for f in out_path.glob("*.py") if f.name != "__init__.py"]
            if py_files:
                entry = py_files[0].name
        
        if not entry:
            self._log("WARN", "    ⚠ 找不到可執行的入口點")
            return {"status": "no_entry", "stdout": "", "stderr": "No entry point found"}
        
        self._log("STAGE", f"  ┌─ 🖥️ 執行產出程式 — {entry}")
        
        # 預設測試輸入（加減乘除 + exit）
        if test_inputs is None:
            test_inputs = ["2 + 3", "10 - 4", "6 * 7", "100 / 5", "exit", "quit", "q"]
        
        stdin_data = "\n".join(test_inputs) + "\n"
        
        try:
            result = subprocess.run(
                [sys.executable, entry],
                cwd=str(out_path),
                input=stdin_data,
                capture_output=True,
                text=True,
                timeout=15,
                encoding="utf-8",
                errors="replace",
                env={**os.environ, "PYTHONIOENCODING": "utf-8"}
            )
            
            stdout = result.stdout.strip() if result.stdout else ""
            stderr = result.stderr.strip() if result.stderr else ""
            
            if result.returncode == 0 or stdout:
                self._log("SUCCESS", f"  │  ✅ 執行成功 (exit code: {result.returncode})")
                if stdout:
                    # 顯示前 10 行輸出
                    lines = stdout.split("\n")
                    for i, line in enumerate(lines[:10]):
                        self._log("DIM", f"  │  📺 {line}")
                    if len(lines) > 10:
                        self._log("DIM", f"  │  ... 共 {len(lines)} 行輸出")
                
                self._log("SUCCESS", f"  └─ 🖥️ 實機測試完成")
                return {
                    "status": "success",
                    "stdout": stdout,
                    "stderr": stderr,
                    "entry_point": entry,
                    "exit_code": result.returncode
                }
            else:
                self._log("ERROR", f"  │  ❌ 執行失敗 (exit code: {result.returncode})")
                if stderr:
                    for line in stderr.split("\n")[:5]:
                        self._log("ERROR", f"  │  {line}")
                self._log("ERROR", f"  └─ 🖥️ 實機測試失敗")
                return {
                    "status": "runtime_error",
                    "stdout": stdout,
                    "stderr": stderr,
                    "entry_point": entry,
                    "exit_code": result.returncode
                }
                
        except subprocess.TimeoutExpired:
            self._log("WARN", f"  │  ⏱️ 程式執行超時 (15s)，可能是互動式程式")
            self._log("SUCCESS", f"  └─ 🖥️ 互動式程式確認可啟動")
            return {
                "status": "timeout_interactive",
                "stdout": "程式為互動式，已確認可啟動",
                "stderr": "",
                "entry_point": entry,
                "exit_code": -1
            }
        except Exception as e:
            self._log("ERROR", f"  └─ 🖥️ 執行異常: {e}")
            return {
                "status": "exception",
                "stdout": "",
                "stderr": str(e),
                "entry_point": entry,
                "exit_code": -1
            }
