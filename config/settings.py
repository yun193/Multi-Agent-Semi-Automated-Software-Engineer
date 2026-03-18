"""
全域設定模組 (Global Settings)
基於 Grok4.2 架構設計 Agent 參數，而非 API 呼叫。
遵循 system_instructions.md 的安全與透明原則。
"""
import os
from pathlib import Path
from pydantic import BaseModel, Field
from typing import Optional


# === 專案路徑 ===
PROJECT_ROOT = Path(__file__).parent.parent
MD_DATA_DIR = PROJECT_ROOT / ".md_data"

# === Grok4.2 架構設定 ===
# Grok4.2 是 Agent 的底層推論架構基底 (非 API 呼叫)
# 所有 Agent 的推理、規劃與代碼生成皆以此架構為核心
class Grok42Config(BaseModel):
    """Grok4.2 架構參數設定 — 底層使用 Gemini API"""
    api_key: str = Field(default_factory=lambda: os.getenv("GEMINI_API_KEY", ""), description="Gemini API Key (從環境變數 GEMINI_API_KEY 讀取)")
    model_name: str = Field(default="gemini-2.0-flash", description="LLM 模型名稱")
    temperature: float = Field(default=0.7, ge=0.0, le=2.0, description="推論溫度")
    max_tokens: int = Field(default=8192, gt=0, description="最大生成 Token 數")
    top_p: float = Field(default=0.9, ge=0.0, le=1.0, description="Top-P 取樣")
    timeout_seconds: int = Field(default=120, gt=0, description="推論超時秒數")
    output_dir: str = Field(default=str(PROJECT_ROOT / "output"), description="產出檔案目錄")


# === 記憶系統設定 ===
class MemoryConfig(BaseModel):
    """EvoAgentX 記憶模組設定"""
    short_term_max_entries: int = Field(default=100, description="短期記憶最大條目數")
    long_term_storage_path: str = Field(
        default=str(PROJECT_ROOT / "data" / "long_term_memory.json"),
        description="長期記憶持久化路徑"
    )
    enable_cross_session: bool = Field(default=True, description="啟用跨對話記憶")


# === 沙盒設定 ===
class SandboxConfig(BaseModel):
    """Docker 隔離執行環境設定"""
    use_docker: bool = Field(default=False, description="是否啟用 Docker 沙盒 (需 Docker 環境)")
    docker_image: str = Field(default="python:3.11-slim", description="Docker 映像")
    execution_timeout: int = Field(default=60, gt=0, description="執行超時秒數")
    max_memory_mb: int = Field(default=512, gt=0, description="最大記憶體 MB")


# === 安全設定 ===
class SecurityConfig(BaseModel):
    """資安防禦設定 - 遵循匿名化與 HITL 原則"""
    enable_anonymization: bool = Field(default=True, description="啟用匿名化機制")
    enable_giskard_scan: bool = Field(default=True, description="啟用 Giskard 安全掃描")
    hitl_enabled: bool = Field(default=True, description="啟用 HITL 人類審批")
    sensitive_patterns: list[str] = Field(
        default=[
            r"(?i)(api[_-]?key|secret|password|token|credential)",
            r"(?i)(aws|azure|gcp)[_-]?(key|secret|token)",
            r"\b[A-Za-z0-9+/]{40,}\b",  # Base64-like strings
        ],
        description="需遮罩的敏感資訊正則表達式"
    )


# === 全域配置 ===
class ProjectConfig(BaseModel):
    """專案全域配置"""
    project_name: str = Field(default="Fully Automated Software Engineer v2")
    grok42: Grok42Config = Field(default_factory=Grok42Config)
    memory: MemoryConfig = Field(default_factory=MemoryConfig)
    sandbox: SandboxConfig = Field(default_factory=SandboxConfig)
    security: SecurityConfig = Field(default_factory=SecurityConfig)
    debug_mode: bool = Field(default=True, description="開發模式 (顯示完整錯誤堆疊)")
    log_level: str = Field(default="INFO", description="日誌等級")


# 單例全域配置實例
_config: Optional[ProjectConfig] = None

def get_config() -> ProjectConfig:
    """取得全域配置 (Singleton)"""
    global _config
    if _config is None:
        _config = ProjectConfig()
    return _config

def reset_config(**kwargs) -> ProjectConfig:
    """重設全域配置"""
    global _config
    _config = ProjectConfig(**kwargs)
    return _config
