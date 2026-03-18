"""
工具接口層 (Toolkits)
基於 EvoAgentX 提供之內建工具庫概念

提供以下工具：
- StorageToolkit: 檔案讀取/寫入/附加/刪除
- CMDToolkit: Shell 命令執行 (含 timeout)
- BrowserUseToolkit: 瀏覽器自動化
- RequestToolkit: HTTP 客戶端
- PostgreSQLToolkit: SQL 執行
- FaissToolkit: 向量搜尋
"""
import os
import sys
import json
import subprocess
from pathlib import Path
from typing import Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field
from rich.console import Console

console = Console()


# ============================================================
# StorageToolkit - 檔案操作
# ============================================================

class StorageToolkit:
    """
    檔案操作工具
    功能：read, write, append, delete, list, exists
    """
    
    def __init__(self, base_path: str = "."):
        self.base_path = Path(base_path).resolve()
    
    def read(self, filepath: str) -> dict:
        """讀取檔案"""
        path = self.base_path / filepath
        try:
            content = path.read_text(encoding="utf-8")
            return {"status": "success", "content": content, "path": str(path)}
        except FileNotFoundError:
            return {"status": "error", "error": f"File not found: {filepath}"}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def write(self, filepath: str, content: str) -> dict:
        """寫入檔案"""
        path = self.base_path / filepath
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
            return {"status": "success", "path": str(path), "bytes": len(content)}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def append(self, filepath: str, content: str) -> dict:
        """附加內容"""
        path = self.base_path / filepath
        try:
            with open(path, "a", encoding="utf-8") as f:
                f.write(content)
            return {"status": "success", "path": str(path)}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def delete(self, filepath: str) -> dict:
        """刪除檔案"""
        path = self.base_path / filepath
        try:
            path.unlink()
            return {"status": "success", "deleted": str(path)}
        except FileNotFoundError:
            return {"status": "error", "error": f"File not found: {filepath}"}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def list_dir(self, dirpath: str = ".") -> dict:
        """列出目錄"""
        path = self.base_path / dirpath
        try:
            items = []
            for item in path.iterdir():
                items.append({
                    "name": item.name,
                    "is_dir": item.is_dir(),
                    "size": item.stat().st_size if item.is_file() else None
                })
            return {"status": "success", "items": items, "count": len(items)}
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def exists(self, filepath: str) -> bool:
        return (self.base_path / filepath).exists()


# ============================================================
# CMDToolkit - Shell 命令執行
# ============================================================

class CMDToolkit:
    """
    Shell/CLI 命令執行工具
    含 timeout 控制，回傳 stdout/stderr
    """
    
    def __init__(self, timeout: int = 30, cwd: Optional[str] = None):
        self.timeout = timeout
        self.cwd = cwd
    
    def execute(self, command: str, timeout: Optional[int] = None) -> dict:
        """執行命令"""
        _timeout = timeout or self.timeout
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=_timeout,
                cwd=self.cwd,
                encoding="utf-8",
                errors="replace"
            )
            return {
                "status": "success" if result.returncode == 0 else "error",
                "returncode": result.returncode,
                "stdout": result.stdout[:2000],  # 限制輸出
                "stderr": result.stderr[:1000],
            }
        except subprocess.TimeoutExpired:
            return {"status": "timeout", "error": f"Command timed out after {_timeout}s"}
        except Exception as e:
            return {"status": "error", "error": str(e)}


# ============================================================
# RequestToolkit - HTTP 客戶端
# ============================================================

class RequestToolkit:
    """
    通用 HTTP 客戶端
    GET / POST / PUT / DELETE
    """
    
    def __init__(self, base_url: str = "", headers: Optional[dict] = None):
        self.base_url = base_url
        self.headers = headers or {}
    
    def _request(self, method: str, url: str, **kwargs) -> dict:
        try:
            import requests
            full_url = f"{self.base_url}{url}" if self.base_url else url
            headers = {**self.headers, **kwargs.pop("headers", {})}
            resp = requests.request(method, full_url, headers=headers, timeout=30, **kwargs)
            return {
                "status": "success",
                "status_code": resp.status_code,
                "body": resp.text[:5000],
                "headers": dict(resp.headers),
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    
    def get(self, url: str, **kwargs) -> dict:
        return self._request("GET", url, **kwargs)
    
    def post(self, url: str, **kwargs) -> dict:
        return self._request("POST", url, **kwargs)
    
    def put(self, url: str, **kwargs) -> dict:
        return self._request("PUT", url, **kwargs)
    
    def delete(self, url: str, **kwargs) -> dict:
        return self._request("DELETE", url, **kwargs)


# ============================================================
# BrowserUseToolkit - 瀏覽器自動化 (Stub)
# ============================================================

class BrowserUseToolkit:
    """
    瀏覽器自動化工具 (Stub - 需第三方驅動)
    功能：navigate, click, fill_form, screenshot, search
    """
    
    def __init__(self):
        self._available = False
    
    def navigate(self, url: str) -> dict:
        return {"status": "stub", "message": f"Navigate to {url} (requires browser driver)"}
    
    def search(self, query: str) -> dict:
        return {"status": "stub", "message": f"Search: {query} (requires browser driver)"}
    
    def screenshot(self, filepath: str) -> dict:
        return {"status": "stub", "message": f"Screenshot -> {filepath} (requires browser driver)"}


# ============================================================
# PostgreSQLToolkit - SQL 執行 (Stub)
# ============================================================

class PostgreSQLToolkit:
    """
    PostgreSQL 工具 (Stub - 需資料庫連線)
    功能：execute_sql, query
    """
    
    def __init__(self, dsn: str = ""):
        self.dsn = dsn
        self._connected = False
    
    def execute_sql(self, sql: str) -> dict:
        return {"status": "stub", "message": f"Execute SQL (requires DB connection): {sql[:50]}..."}
    
    def query(self, sql: str) -> dict:
        return {"status": "stub", "message": f"Query (requires DB connection): {sql[:50]}..."}


# ============================================================
# FaissToolkit - 向量搜尋 (Stub)
# ============================================================

class FaissToolkit:
    """
    向量資料庫工具 (Stub - 需 faiss-cpu/gpu)
    功能：add_vectors, search, get_similar
    """
    
    def __init__(self, dimension: int = 768):
        self.dimension = dimension
        self._index = None
    
    def add_vectors(self, vectors: list, metadata: list) -> dict:
        return {"status": "stub", "message": f"Add {len(vectors)} vectors (requires faiss)"}
    
    def search(self, query_vector: list, top_k: int = 5) -> dict:
        return {"status": "stub", "message": f"Search top-{top_k} (requires faiss)"}


# ============================================================
# 工具註冊表
# ============================================================

TOOLKIT_REGISTRY = {
    "StorageToolkit": StorageToolkit,
    "CMDToolkit": CMDToolkit,
    "RequestToolkit": RequestToolkit,
    "BrowserUseToolkit": BrowserUseToolkit,
    "PostgreSQLToolkit": PostgreSQLToolkit,
    "FaissToolkit": FaissToolkit,
}


def create_toolkit(name: str, **kwargs) -> Any:
    """工廠方法：根據名稱建立 Toolkit"""
    cls = TOOLKIT_REGISTRY.get(name)
    if cls is None:
        raise ValueError(f"Unknown toolkit: {name}. Available: {list(TOOLKIT_REGISTRY.keys())}")
    return cls(**kwargs)
