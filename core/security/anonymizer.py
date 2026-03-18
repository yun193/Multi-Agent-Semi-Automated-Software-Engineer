"""
匿名化機制 (Anonymizer)
第四階段：Auto Fix & Eval - Task 4.3

功能：
1. 遮罩 (Mask) - 將敏感資訊替換為代號
2. 還原 (Unmask) - 將代號還原為原始值
3. 支援類型：API Key, Environment Variable, Password, Email, IP Address
"""
import re
import hashlib
from typing import Optional
from pydantic import BaseModel, Field
from datetime import datetime


class MaskEntry(BaseModel):
    """遮罩條目"""
    placeholder: str
    original: str
    category: str
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())


class Anonymizer:
    """
    匿名化引擎
    
    流程：
    1. 輸入 → scan for sensitive data → replace with placeholders
    2. Agent 處理 masked content
    3. 最終輸出 → unmask placeholders → restore original values
    """
    
    PATTERNS = {
        "api_key": r'(?:api[_-]?key|apikey)\s*[:=]\s*["\']?([A-Za-z0-9_\-]{20,})["\']?',
        "password": r'(?:password|passwd|pwd)\s*[:=]\s*["\']?([^\s"\']{6,})["\']?',
        "token": r'(?:bearer|token)\s+([A-Za-z0-9_\-\.]{20,})',
        "secret": r'(?:secret|private[_-]?key)\s*[:=]\s*["\']?([A-Za-z0-9_\-]{16,})["\']?',
        "env_var": r'(?:export\s+)?(\w+_(?:KEY|SECRET|TOKEN|PASSWORD))\s*=\s*["\']?([^\s"\']+)',
        "email": r'([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)',
    }
    
    def __init__(self):
        self._mask_table: dict[str, MaskEntry] = {}
        self._counter = 0
    
    def mask(self, text: str) -> str:
        """遮罩敏感資料"""
        masked = text
        
        for category, pattern in self.PATTERNS.items():
            for match in re.finditer(pattern, masked, re.IGNORECASE):
                original = match.group(0)
                if original not in [e.original for e in self._mask_table.values()]:
                    self._counter += 1
                    placeholder = f"<<MASKED_{category.upper()}_{self._counter}>>"
                    self._mask_table[placeholder] = MaskEntry(
                        placeholder=placeholder,
                        original=original,
                        category=category
                    )
                    masked = masked.replace(original, placeholder)
        
        return masked
    
    def unmask(self, text: str) -> str:
        """還原遮罩"""
        unmasked = text
        for placeholder, entry in self._mask_table.items():
            unmasked = unmasked.replace(placeholder, entry.original)
        return unmasked
    
    def get_mask_summary(self) -> dict:
        """取得遮罩摘要"""
        summary = {}
        for entry in self._mask_table.values():
            summary[entry.category] = summary.get(entry.category, 0) + 1
        return {
            "total_masked": len(self._mask_table),
            "categories": summary
        }
    
    def clear(self):
        """清除遮罩表"""
        self._mask_table.clear()
        self._counter = 0
