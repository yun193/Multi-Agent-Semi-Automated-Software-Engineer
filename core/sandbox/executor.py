"""
沙盒執行環境 (Sandbox Execution Environment)
第三階段：Self-Evolution

功能：
1. PythonInterpreter - 受控 Python 程式碼執行（權限隔離）
2. DockerInterpreter - Docker 容器內隔離執行
3. SandboxManager - 統一管理器

安全特性：
- 超時控制 (timeout)
- 記憶體限制 (memory_limit)
- 檔案系統隔離
- 網路存取控制
- 輸出截斷 (max_output)
"""
import sys
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field
from rich.console import Console

console = Console()


class ExecutionResult(BaseModel):
    """執行結果"""
    status: str  # success, error, timeout, security_blocked
    stdout: str = ""
    stderr: str = ""
    returncode: int = -1
    execution_time_ms: float = 0.0
    sandbox_type: str = ""  # python, docker
    metadata: dict = Field(default_factory=dict)


# ============================================================
# PythonInterpreter - 受控 Python 執行
# ============================================================

class PythonInterpreter:
    """
    PythonInterpreterToolkit
    
    在受控環境下執行 Python 程式碼片段。
    - 限制危險操作（os.system, subprocess, __import__）
    - 超時保護
    - 輸出長度限制
    """
    
    # 禁止的模組/函數
    BLOCKED_PATTERNS = [
        "os.system", "os.popen", "os.exec",
        "subprocess", "shutil.rmtree",
        "__import__('os')", "__import__('subprocess')",
        "eval(", "exec(",
        "open('/etc", "open('C:\\\\Windows",
    ]
    
    def __init__(self, timeout: int = 30, max_output: int = 5000):
        self.timeout = timeout
        self.max_output = max_output
    
    def execute(self, code: str, timeout: Optional[int] = None) -> ExecutionResult:
        """執行 Python 程式碼"""
        _timeout = timeout or self.timeout
        start_time = datetime.now()
        
        # 安全檢查
        for pattern in self.BLOCKED_PATTERNS:
            if pattern in code:
                return ExecutionResult(
                    status="security_blocked",
                    stderr=f"Blocked pattern detected: {pattern}",
                    sandbox_type="python"
                )
        
        # 寫入暫存檔案執行
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".py", delete=False, encoding="utf-8"
            ) as f:
                f.write(code)
                tmp_path = f.name
            
            result = subprocess.run(
                [sys.executable, tmp_path],
                capture_output=True,
                text=True,
                timeout=_timeout,
                encoding="utf-8",
                errors="replace"
            )
            
            elapsed = (datetime.now() - start_time).total_seconds() * 1000
            
            return ExecutionResult(
                status="success" if result.returncode == 0 else "error",
                stdout=result.stdout[:self.max_output],
                stderr=result.stderr[:self.max_output],
                returncode=result.returncode,
                execution_time_ms=elapsed,
                sandbox_type="python"
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                status="timeout",
                stderr=f"Execution timed out after {_timeout}s",
                sandbox_type="python"
            )
        except Exception as e:
            return ExecutionResult(
                status="error",
                stderr=str(e),
                sandbox_type="python"
            )
        finally:
            try:
                os.unlink(tmp_path)
            except:
                pass


# ============================================================
# DockerInterpreter - Docker 容器隔離執行
# ============================================================

class DockerInterpreter:
    """
    DockerInterpreterToolkit
    
    在 Docker 容器內隔離執行程式碼。
    - 完全隔離的檔案系統
    - 網路控制
    - 記憶體限制
    """
    
    def __init__(self, image: str = "python:3.11-slim", 
                 timeout: int = 60, memory_limit: str = "256m"):
        self.image = image
        self.timeout = timeout
        self.memory_limit = memory_limit
        self._docker_available = self._check_docker()
    
    def _check_docker(self) -> bool:
        """檢查 Docker 是否可用"""
        try:
            result = subprocess.run(
                ["docker", "version"],
                capture_output=True, text=True, timeout=5
            )
            return result.returncode == 0
        except (FileNotFoundError, subprocess.TimeoutExpired):
            return False
    
    @property
    def is_available(self) -> bool:
        return self._docker_available
    
    def execute(self, code: str, deps: Optional[list[str]] = None,
                timeout: Optional[int] = None) -> ExecutionResult:
        """在 Docker 中執行程式碼"""
        _timeout = timeout or self.timeout
        
        if not self._docker_available:
            return ExecutionResult(
                status="error",
                stderr="Docker is not available. Install Docker to use isolated execution.",
                sandbox_type="docker",
                metadata={"fallback": "python_interpreter"}
            )
        
        start_time = datetime.now()
        
        try:
            # 建構執行腳本
            setup_cmds = ""
            if deps:
                setup_cmds = f"pip install --quiet {' '.join(deps)} && "
            
            cmd = [
                "docker", "run", "--rm",
                "--memory", self.memory_limit,
                "--network", "none",  # 無網路
                "--read-only",
                "--tmpfs", "/tmp:size=64m",
                self.image,
                "sh", "-c",
                f"{setup_cmds}python -c \"{code}\""
            ]
            
            result = subprocess.run(
                cmd, capture_output=True, text=True,
                timeout=_timeout, encoding="utf-8", errors="replace"
            )
            
            elapsed = (datetime.now() - start_time).total_seconds() * 1000
            
            return ExecutionResult(
                status="success" if result.returncode == 0 else "error",
                stdout=result.stdout[:5000],
                stderr=result.stderr[:5000],
                returncode=result.returncode,
                execution_time_ms=elapsed,
                sandbox_type="docker",
                metadata={"image": self.image, "memory_limit": self.memory_limit}
            )
        except subprocess.TimeoutExpired:
            return ExecutionResult(
                status="timeout",
                stderr=f"Docker execution timed out after {_timeout}s",
                sandbox_type="docker"
            )
        except Exception as e:
            return ExecutionResult(
                status="error",
                stderr=str(e),
                sandbox_type="docker"
            )


# ============================================================
# SandboxManager - 統一管理器
# ============================================================

class SandboxManager:
    """
    沙盒統一管理器
    
    策略：
    1. 優先嘗試 Docker（更安全）
    2. Docker 不可用時 Fallback 到 PythonInterpreter
    """
    
    def __init__(self):
        self.python = PythonInterpreter()
        self.docker = DockerInterpreter()
    
    def execute(self, code: str, prefer_docker: bool = True,
                deps: Optional[list[str]] = None,
                timeout: Optional[int] = None) -> ExecutionResult:
        """
        智慧選擇沙盒執行
        
        Args:
            code: 要執行的程式碼
            prefer_docker: 優先使用 Docker
            deps: 額外依賴
            timeout: 超時時間
        """
        if prefer_docker and self.docker.is_available:
            return self.docker.execute(code, deps=deps, timeout=timeout)
        else:
            return self.python.execute(code, timeout=timeout)
    
    @property
    def available_backends(self) -> list[str]:
        backends = ["python"]
        if self.docker.is_available:
            backends.append("docker")
        return backends
