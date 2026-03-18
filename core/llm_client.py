"""
LLM 客戶端 (Gemini API)
半自動軟體工程師系統 v2

使用 Google Gemini API (google.genai) 進行推論。
環境變數：GEMINI_API_KEY
"""
import os
import json
import re
from typing import Optional

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

from google import genai
from google.genai import types


class LLMClient:
    """
    Gemini API 客戶端
    
    所有 Agent 透過此客戶端呼叫 Gemini 進行推論。
    """
    
    _instance: Optional["LLMClient"] = None
    
    def __init__(self, api_key: Optional[str] = None, model_name: str = "gemini-2.0-flash"):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        if not self.api_key:
            raise ValueError(
                "未設定 Gemini API Key。\n"
                "請設定環境變數：set GEMINI_API_KEY=your-key\n"
                "或在 .env 檔案中設定：GEMINI_API_KEY=your-key"
            )
        
        self.client = genai.Client(api_key=self.api_key)
        self.model_name = model_name
        self._usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "api_calls": 0}
    
    @classmethod
    def get_instance(cls, **kwargs) -> "LLMClient":
        """取得單例 LLM Client"""
        if cls._instance is None:
            cls._instance = cls(**kwargs)
        return cls._instance
    
    @classmethod
    def reset(cls):
        """重設單例"""
        cls._instance = None
    
    def set_model(self, model_name: str):
        """切換模型（不需重建 Client）"""
        self.model_name = model_name
    
    def chat(self, system_prompt: str, user_prompt: str,
             temperature: float = 0.7, max_tokens: int = 8192) -> str:
        """
        呼叫 Gemini 進行推論
        
        Args:
            system_prompt: 系統提示（角色設定）
            user_prompt: 使用者提示
            temperature: 溫度
            max_tokens: 最大 token 數
        
        Returns:
            LLM 回應的文字
        """
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=temperature,
            max_output_tokens=max_tokens,
        )
        
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=config,
        )
        self._accumulate_usage(response)
        return response.text
    
    def chat_json(self, system_prompt: str, user_prompt: str, **kwargs) -> dict:
        """
        呼叫 LLM 並解析 JSON 回應
        
        使用 Gemini 的 response_mime_type="application/json" 確保回傳合法 JSON。
        永遠回傳 dict（即使 LLM 回傳 list 或其他型別）。
        """
        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            temperature=kwargs.get("temperature", 0.7),
            max_output_tokens=kwargs.get("max_tokens", 8192),
            response_mime_type="application/json",
        )
        
        response = self.client.models.generate_content(
            model=self.model_name,
            contents=user_prompt,
            config=config,
        )
        self._accumulate_usage(response)
        
        raw = response.text.strip()
        
        def _ensure_dict(parsed):
            """確保回傳值永遠是 dict"""
            if isinstance(parsed, dict):
                return parsed
            if isinstance(parsed, list) and len(parsed) > 0:
                # LLM 有時用 [{...}] 包裹，取第一個 dict
                for item in parsed:
                    if isinstance(item, dict):
                        return item
                return {"data": parsed}
            return {"data": parsed}
        
        # 嘗試直接解析（response_mime_type 應該保證合法 JSON）
        try:
            return _ensure_dict(json.loads(raw))
        except json.JSONDecodeError:
            pass
        
        # Fallback: 移除 code fence
        cleaned = raw
        if cleaned.startswith("```"):
            cleaned = re.sub(r'^```(?:json)?\s*\n?', '', cleaned, count=1)
            cleaned = re.sub(r'\n?\s*```\s*$', '', cleaned, count=1)
        
        try:
            return _ensure_dict(json.loads(cleaned))
        except json.JSONDecodeError:
            pass
        
        # Fallback: 找最外層 JSON 物件
        brace_start = cleaned.find('{')
        if brace_start >= 0:
            depth = 0
            in_string = False
            escape_next = False
            for i in range(brace_start, len(cleaned)):
                c = cleaned[i]
                if escape_next:
                    escape_next = False
                    continue
                if c == '\\':
                    escape_next = True
                    continue
                if c == '"' and not escape_next:
                    in_string = not in_string
                    continue
                if not in_string:
                    if c == '{':
                        depth += 1
                    elif c == '}':
                        depth -= 1
                        if depth == 0:
                            try:
                                return _ensure_dict(json.loads(cleaned[brace_start:i+1]))
                            except json.JSONDecodeError:
                                break
        
        return {"raw_response": raw, "_parse_error": True}
    
    def generate_code(self, system_prompt: str, user_prompt: str, **kwargs) -> str:
        """
        專門用於程式碼生成
        
        自動移除 markdown code fence。
        """
        raw = self.chat(system_prompt, user_prompt, temperature=0.3, **kwargs)
        
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            lines = cleaned.split("\n")
            if lines[0].startswith("```"):
                lines = lines[1:]
            if lines and lines[-1].strip() == "```":
                lines = lines[:-1]
            cleaned = "\n".join(lines)
        
        return cleaned

    def _accumulate_usage(self, response):
        """從 response.usage_metadata 累加 token 使用量"""
        try:
            meta = getattr(response, 'usage_metadata', None)
            if meta:
                self._usage["prompt_tokens"] += getattr(meta, 'prompt_token_count', 0) or 0
                self._usage["completion_tokens"] += getattr(meta, 'candidates_token_count', 0) or 0
                self._usage["total_tokens"] += getattr(meta, 'total_token_count', 0) or 0
                self._usage["api_calls"] += 1
        except Exception:
            self._usage["api_calls"] += 1

    def get_usage(self) -> dict:
        """取得累計 token 使用量"""
        return dict(self._usage)

    def reset_usage(self):
        """重設 token 使用量計數器"""
        self._usage = {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "api_calls": 0}
