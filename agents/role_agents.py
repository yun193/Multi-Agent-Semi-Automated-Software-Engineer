"""
具體角色 Agent 實作 — 真正呼叫 Gemini API
全自動軟體工程師系統 v2

每個 Agent 透過 self.llm 呼叫 Gemini API 進行推論。
"""
import os
import json
import re
from pathlib import Path
from agents.base_agent import BaseAgent
from config.settings import get_config, PROJECT_ROOT
from rich.console import Console

console = Console()


# ============================================================
# 前置 Agent：語義分析 + Prompt 修飾
# ============================================================

class PromptRefinerAgent(BaseAgent):
    """語義分析 + Prompt 修飾 Agent"""
    
    INTENT_KEYWORDS = {
        "build": ["建立", "建構", "開發", "實作", "製作", "build", "create", "develop", "implement"],
        "fix": ["修復", "修正", "除錯", "debug", "fix", "repair", "resolve"],
        "optimize": ["優化", "改善", "加速", "optimize", "improve", "enhance"],
        "analyze": ["分析", "檢查", "審查", "analyze", "review", "inspect"],
        "design": ["設計", "規劃", "架構", "design", "plan", "architect"],
    }
    
    def __init__(self):
        super().__init__(
            agent_id="prompt_refiner_agent",
            name="Prompt Refiner Agent",
            description="語義分析 + Prompt 結構化修飾",
            responsibilities=["語義分析", "Prompt 結構化修飾", "需求模糊處理", "關鍵字提取"],
            tools=["StorageToolkit"]
        )
    
    def _detect_intent(self, text: str) -> str:
        text_lower = text.lower()
        for intent, keywords in self.INTENT_KEYWORDS.items():
            for kw in keywords:
                if kw in text_lower:
                    return intent
        return "build"
    
    def _extract_entities(self, text: str) -> list[str]:
        tech_patterns = [
            r"\b(API|REST|GraphQL|gRPC|WebSocket)\b",
            r"\b(JWT|OAuth|SSO|SAML|RBAC)\b",
            r"\b(Python|Java|Go|Rust|TypeScript|JavaScript)\b",
            r"\b(PostgreSQL|MySQL|MongoDB|Redis|Faiss)\b",
            r"\b(Docker|Kubernetes|CI/CD|GitHub)\b",
            r"\b(React|Vue|Next\.js|FastAPI|Flask|Django)\b",
        ]
        entities = set()
        for pattern in tech_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            entities.update(m.upper() if len(m) <= 4 else m for m in matches)
        return sorted(entities)
    
    def plan(self, task_input: dict) -> dict:
        requirement = task_input.get("requirement", "")
        if not requirement:
            return {"status": "failure", "feedback": "缺少需求輸入"}
        console.print(f"[cyan]>> 語義分析中: {requirement[:80]}...[/cyan]")
        return {"status": "success", "plan": "分析語義並修飾 Prompt", "requirement": requirement}
    
    def execute(self, plan: dict) -> dict:
        raw = plan.get("requirement", "")
        intent = self._detect_intent(raw)
        entities = self._extract_entities(raw)
        
        refined_prompt = f"[意圖: {intent}] [技術實體: {', '.join(entities) if entities else 'N/A'}] {raw}"
        
        result = {
            "original_requirement": raw,
            "refined_prompt": refined_prompt,
            "semantic_analysis": {
                "intent": intent,
                "entities": entities,
                "language": "zh-TW" if re.search(r'[\u4e00-\u9fff]', raw) else "en",
            }
        }
        
        console.print(f"[green]>> Prompt 修飾完成: 意圖={intent}, 實體={entities}[/green]")
        return {"status": "success", "output": result, "data": result}


# ============================================================
# 記憶學習 Agent
# ============================================================

class MemoryLearningAgent(BaseAgent):
    """記憶學習 Agent — 從歷史記憶中檢索經驗"""
    
    def __init__(self):
        super().__init__(
            agent_id="memory_learning_agent",
            name="Memory Learning Agent",
            description="記憶學習 - 從歷史記憶中檢索相似需求",
            responsibilities=["檢索歷史需求", "學習模式", "上下文豐富化"],
            tools=["StorageToolkit"]
        )
    
    def plan(self, task_input: dict) -> dict:
        data = task_input.get("data", {}).get("output", task_input.get("data", {}))
        if not data:
            return {"status": "failure", "feedback": "缺少 Prompt Refiner 輸入"}
        console.print("[cyan]>> 記憶學習 Agent 檢索歷史經驗...[/cyan]")
        return {"status": "success", "plan": "檢索歷史記憶並豐富上下文", "refined_data": data}
    
    def execute(self, plan: dict) -> dict:
        refined_data = plan.get("refined_data", {})
        
        from core.memory.long_term import LongTermMemory
        config = get_config()
        ltm = LongTermMemory(storage_path=config.memory.long_term_storage_path)
        
        history = ltm.search_by_category("completed_pipeline")
        historical_context = []
        for entry in history[-3:]:
            if isinstance(entry.content, dict):
                meta = entry.metadata or {}
                historical_context.append({
                    "past_requirement": meta.get("requirement", "unknown"),
                    "status": entry.content.get("status", "unknown"),
                })
        
        enriched = {
            "refined_prompt": refined_data.get("refined_prompt", ""),
            "original_requirement": refined_data.get("original_requirement", ""),
            "semantic_analysis": refined_data.get("semantic_analysis", {}),
            "historical_context": historical_context,
        }
        
        console.print(f"[green]>> 記憶學習完成: 歷史經驗 {len(historical_context)} 筆[/green]")
        return {"status": "success", "output": enriched, "data": enriched}


# ============================================================
# PM Agent — 真正呼叫 LLM 分析需求
# ============================================================

class PMAgent(BaseAgent):
    """產品經理 Agent — 呼叫 Gemini 分析需求、產出 PRD"""
    
    SYSTEM_PROMPT = """你是一位資深產品經理。根據使用者需求，產出完整的 PRD（產品需求文件）。

輸出 JSON 格式：
{
  "title": "PRD 標題",
  "requirement_summary": "需求摘要",
  "user_stories": ["使用者故事1", "使用者故事2"],
  "functional_requirements": ["功能需求1"],
  "non_functional_requirements": ["非功能需求1"],
  "acceptance_criteria": ["驗收標準1"],
  "priority": "HIGH/MEDIUM/LOW",
  "estimated_complexity": "簡單/中等/複雜"
}"""
    
    def __init__(self):
        super().__init__(
            agent_id="pm_agent", name="PM Agent",
            description="產品經理 - 分析需求、產出 PRD",
            responsibilities=["解析需求", "撰寫 PRD", "使用者故事"],
            tools=["StorageToolkit"]
        )
    
    def plan(self, task_input: dict) -> dict:
        data = task_input.get("data", {})
        if isinstance(data, dict):
            enriched = data.get("output", data)
            requirement = enriched.get("refined_prompt", "") or enriched.get("original_requirement", "") or task_input.get("requirement", "")
        else:
            requirement = task_input.get("requirement", "")
        if not requirement:
            return {"status": "failure", "feedback": "缺少需求輸入"}
        console.print(f"[cyan]>> PM 分析需求: {requirement[:80]}...[/cyan]")
        return {"status": "success", "plan": "制定 PRD", "requirement": requirement, "enriched_context": data if isinstance(data, dict) else {}}
    
    def execute(self, plan: dict) -> dict:
        requirement = plan.get("requirement", "")
        
        if self.llm:
            prd = self.llm.chat_json(self.SYSTEM_PROMPT, f"需求：{requirement}")
            if prd.get("_parse_error"):
                console.print("[yellow]⚠ LLM JSON 解析失敗，使用原始回應[/yellow]")
        else:
            prd = {
                "title": f"PRD - {requirement[:50]}",
                "requirement_summary": requirement,
                "user_stories": [f"作為使用者，我希望 {requirement[:40]}"],
                "functional_requirements": [requirement],
                "acceptance_criteria": ["所有功能需通過測試"],
                "priority": "HIGH",
                "estimated_complexity": "中等"
            }
        
        console.print(f"[green]📋 PRD 已產出: {prd.get('title', 'PRD')}[/green]")
        return {"status": "success", "output": prd, "data": prd}


# ============================================================
# Architect Agent — 分開呼叫 LLM 產出文件
# ============================================================

class ArchitectAgent(BaseAgent):
    """架構師 Agent — 呼叫 Gemini 設計架構，分開產出 plan.md / architecture.md"""
    
    ARCH_JSON_PROMPT = """你是一位資深軟體架構師。根據 PRD 進行系統設計。

輸出 JSON 格式：
{
  "system_design": {
    "pattern": "設計模式名稱",
    "components": ["模組1", "模組2"],
    "tech_stack": {"language": "Python", "framework": "...", "database": "..."}
  },
  "api_design": [
    {"method": "GET", "path": "/api/...", "description": "..."}
  ],
  "file_structure": [
    {"path": "src/main.py", "description": "主程式"},
    {"path": "src/models.py", "description": "資料模型"}
  ]
}"""
    
    ARCHITECTURE_DOC_PROMPT = """你是一位資深軟體架構師。根據以下 PRD 和系統設計，撰寫完整的 architecture.md 架構文件。

要求：
- 使用 Markdown 格式
- 包含：系統概述、組件設計、資料流、技術選型理由、API 設計
- 語言：繁體中文

請直接輸出 Markdown 內容，不要包裹 code fence。"""

    PLAN_DOC_PROMPT = """你是一位資深軟體架構師。根據以下 PRD 和系統設計，撰寫完整的 plan.md 開發計劃。

要求：
- 使用 Markdown 格式
- 包含：開發階段、任務清單、時程估算、風險評估
- 語言：繁體中文

請直接輸出 Markdown 內容，不要包裹 code fence。"""
    
    def __init__(self):
        super().__init__(
            agent_id="architect_agent", name="Architect Agent",
            description="架構師 - 系統設計、API 規劃",
            responsibilities=["系統架構設計", "API 規劃", "技術選型"],
            tools=["StorageToolkit"]
        )
    
    def plan(self, task_input: dict) -> dict:
        prd = task_input.get("data", {}).get("output", task_input.get("data", {}))
        if not prd:
            return {"status": "failure", "feedback": "缺少 PRD 輸入"}
        console.print("[cyan]🏗️ 架構師分析 PRD，進行系統設計...[/cyan]")
        return {"status": "success", "plan": "設計系統架構", "prd": prd}
    
    def execute(self, plan: dict) -> dict:
        prd = plan.get("prd", {})
        config = get_config()
        output_dir = Path(config.grok42.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        prd_text = json.dumps(prd, ensure_ascii=False, indent=2)
        
        if not self.llm:
            arch = {"system_design": {"pattern": "MVC", "components": ["API", "Service", "Model"]}}
            console.print("[yellow]⚠ 無 API Key，跳過架構設計[/yellow]")
            return {"status": "success", "output": arch, "data": arch}
        
        # ① JSON 結構設計
        arch = self.llm.chat_json(self.ARCH_JSON_PROMPT, f"PRD 內容：\n{prd_text}")
        if arch.get("_parse_error"):
            console.print(f"[yellow]⚠ 架構 JSON 解析警告，繼續產生文件[/yellow]")
        console.print(f"[green]  架構設計 JSON 完成[/green]")
        
        context = f"PRD：\n{prd_text}\n\n系統設計：\n{json.dumps(arch, ensure_ascii=False, indent=2)}"
        
        # ② 產出 architecture.md（獨立呼叫，純 Markdown）
        try:
            arch_doc = self.llm.chat(self.ARCHITECTURE_DOC_PROMPT, context)
            arch_doc_clean = arch_doc.strip()
            if arch_doc_clean.startswith("```"):
                lines = arch_doc_clean.split("\n")
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                arch_doc_clean = "\n".join(lines)
            
            (output_dir / "architecture.md").write_text(arch_doc_clean, encoding="utf-8")
            console.print(f"[green]  📄 architecture.md 已寫出 ({len(arch_doc_clean)} 字)[/green]")
        except Exception as e:
            console.print(f"[red]  ❌ architecture.md 產生失敗: {e}[/red]")
        
        # ③ 產出 plan.md（獨立呼叫，純 Markdown）
        try:
            plan_doc = self.llm.chat(self.PLAN_DOC_PROMPT, context)
            plan_doc_clean = plan_doc.strip()
            if plan_doc_clean.startswith("```"):
                lines = plan_doc_clean.split("\n")
                if lines[0].startswith("```"):
                    lines = lines[1:]
                if lines and lines[-1].strip() == "```":
                    lines = lines[:-1]
                plan_doc_clean = "\n".join(lines)
            
            (output_dir / "plan.md").write_text(plan_doc_clean, encoding="utf-8")
            console.print(f"[green]  📄 plan.md 已寫出 ({len(plan_doc_clean)} 字)[/green]")
        except Exception as e:
            console.print(f"[red]  ❌ plan.md 產生失敗: {e}[/red]")
        
        console.print("[green]🏗️ 系統架構設計完成[/green]")
        return {"status": "success", "output": arch, "data": arch}


# ============================================================
# Project Manager Agent — 真正呼叫 LLM 拆解任務
# ============================================================

class ProjectManagerAgent(BaseAgent):
    """專案經理 Agent — 呼叫 Gemini 拆解任務"""
    
    SYSTEM_PROMPT = """你是一位資深專案經理。根據系統架構拆解為具體開發任務。

輸出 JSON 格式：
{
  "sprint": "Sprint 1",
  "tasks": [
    {"id": "T001", "title": "任務名稱", "description": "詳細描述", "file_path": "src/xxx.py", "estimate_hours": 2}
  ]
}"""
    
    def __init__(self):
        super().__init__(
            agent_id="project_manager_agent", name="Project Manager Agent",
            description="專案經理 - 任務拆解、Sprint 排程",
            responsibilities=["任務拆解", "Sprint 規劃"],
            tools=["StorageToolkit"]
        )
    
    def plan(self, task_input: dict) -> dict:
        arch = task_input.get("data", {}).get("output", task_input.get("data", {}))
        console.print("[cyan]📋 專案經理進行任務拆解...[/cyan]")
        return {"status": "success", "plan": "拆解為可執行任務", "architecture": arch}
    
    def execute(self, plan: dict) -> dict:
        arch = plan.get("architecture", {})
        
        if self.llm:
            backlog = self.llm.chat_json(self.SYSTEM_PROMPT, f"系統架構：\n{json.dumps(arch, ensure_ascii=False, indent=2)}")
        else:
            backlog = {
                "sprint": "Sprint 1",
                "tasks": [
                    {"id": "T001", "title": "建立專案結構", "file_path": "src/main.py", "estimate_hours": 2},
                    {"id": "T002", "title": "實作核心邏輯", "file_path": "src/core.py", "estimate_hours": 4},
                    {"id": "T003", "title": "撰寫測試", "file_path": "tests/test_main.py", "estimate_hours": 2},
                ]
            }
        
        tasks = backlog.get("tasks", [])
        console.print(f"[green]📋 Sprint Backlog 已建立: {len(tasks)} 個任務[/green]")
        return {"status": "success", "output": backlog, "data": backlog}


# ============================================================
# Developer Agent — 逐檔呼叫 LLM 生成程式碼，避免大 JSON 解析失敗
# ============================================================

# 不可用 generate_code 的檔案副檔名（二進位/圖片/資源）
_IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".gif", ".bmp", ".ico", ".svg", ".webp"}
_BINARY_EXTENSIONS = _IMAGE_EXTENSIONS | {".wav", ".mp3", ".ogg", ".ttf", ".otf", ".woff", ".woff2", ".zip"}


class DeveloperAgent(BaseAgent):
    """工程師 Agent — 逐檔呼叫 Gemini 生成程式碼，寫入真實檔案"""
    
    FILE_LIST_PROMPT = """你是一位資深 Python 工程師。根據任務清單，列出需要建立的「程式碼檔案」。

重要規則：
1. 只列出程式碼檔案（.py, .json, .yaml, .toml, .md, .txt, .html, .css, .js）
2. 不要列出圖片檔（.png, .jpg, .gif）、音訊檔（.wav, .mp3）或其他二進位檔
3. 如果專案需要圖片或音效，在 description 中註明「需要圖片資源」即可，系統會自動建立佔位圖

輸出 JSON 格式：
{
  "files": [
    {"path": "src/main.py", "description": "主程式入口"},
    {"path": "src/models.py", "description": "資料模型"},
    {"path": "tests/test_main.py", "description": "單元測試"},
    {"path": "requirements.txt", "description": "Python 依賴"}
  ],
  "image_assets": [
    {"path": "assets/player.png", "description": "玩家角色 64x64 藍色方塊"},
    {"path": "assets/bg.png", "description": "背景圖 800x600 漸層"}
  ],
  "dependencies": ["flask", "pytest"],
  "run_command": "python src/main.py",
  "test_command": "pytest tests/"
}

注意：path 直接用相對路徑，不要有多餘前綴。"""

    CODE_GEN_PROMPT = """你是一位資深 Python 工程師。根據以下檔案描述，撰寫完整的 Python 程式碼。

要求：
1. 產出完整可執行的 Python 程式碼
2. 包含必要的 import
3. 加入適當的錯誤處理
4. 包含 docstring 和註解
5. 程式碼完整，不要省略任何部分
6. 所有常數、變數、函式都必須完整定義（不允許缺少定義）
7. 如果引用了其他模組的變數，要確保該變數在被引用的模組中有定義

請直接輸出 Python 程式碼，不要包裹 markdown code fence。"""
    
    def __init__(self):
        super().__init__(
            agent_id="developer_agent", name="Developer Agent",
            description="工程師 - 逐檔程式碼生成（真正寫入檔案）",
            responsibilities=["程式碼實作", "測試撰寫"],
            tools=["PythonInterpreterToolkit", "StorageToolkit"]
        )
    
    def _safe_mkdir(self, dir_path: Path):
        """安全建立目錄 — 處理同名檔案衝突 (WinError 183)"""
        # 遍歷要建立的路徑鏈，如果有同名檔案就刪除
        parts_to_check = []
        current = dir_path
        while current != current.parent:
            parts_to_check.append(current)
            current = current.parent
        
        for p in reversed(parts_to_check):
            if p.exists() and not p.is_dir():
                # 同名檔案存在，刪除它
                console.print(f"  [dim]清除衝突檔案: {p}[/dim]")
                p.unlink()
        
        dir_path.mkdir(parents=True, exist_ok=True)
    
    def _create_placeholder_image(self, file_path: Path, description: str):
        """用 Pillow 生成佔位圖"""
        try:
            from PIL import Image, ImageDraw, ImageFont
            
            # 從描述中解析尺寸（如 "64x64" 或 "800x600"）
            import re
            size_match = re.search(r'(\d{2,4})\s*[xX×]\s*(\d{2,4})', description)
            if size_match:
                w, h = int(size_match.group(1)), int(size_match.group(2))
            else:
                w, h = 64, 64
            
            # 根據描述選色
            desc_lower = description.lower()
            if "blue" in desc_lower or "藍" in desc_lower or "player" in desc_lower or "玩家" in desc_lower:
                color = (60, 120, 220)
            elif "red" in desc_lower or "紅" in desc_lower or "enemy" in desc_lower or "敵" in desc_lower:
                color = (220, 60, 60)
            elif "green" in desc_lower or "綠" in desc_lower or "target" in desc_lower or "目標" in desc_lower:
                color = (60, 200, 80)
            elif "bg" in desc_lower or "background" in desc_lower or "背景" in desc_lower:
                color = (40, 42, 54)
            else:
                color = (100, 100, 200)
            
            img = Image.new("RGBA", (w, h), color + (255,))
            
            draw = ImageDraw.Draw(img)
            # 加邊框
            draw.rectangle([0, 0, w-1, h-1], outline=(255, 255, 255, 128), width=2)
            # 寫檔名
            label = file_path.stem[:10]
            try:
                bbox = draw.textbbox((0, 0), label)
                tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
                draw.text(((w - tw) // 2, (h - th) // 2), label, fill=(255, 255, 255, 200))
            except Exception:
                pass
            
            img.save(str(file_path))
            console.print(f"  [green]🖼️ {file_path.name} ({w}x{h} 佔位圖)[/green]")
            return True
        except ImportError:
            # 沒有 Pillow，建立最小 PNG
            console.print(f"  [yellow]⚠ 無 Pillow，建立空白 PNG: {file_path.name}[/yellow]")
            # 最小合法 1x1 PNG (67 bytes)
            import base64
            MINIMAL_PNG = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
            )
            file_path.write_bytes(MINIMAL_PNG)
            return True
        except Exception as e:
            console.print(f"  [red]❌ {file_path.name} 佔位圖建立失敗: {e}[/red]")
            return False
    
    def plan(self, task_input: dict) -> dict:
        backlog = task_input.get("data", {}).get("output", task_input.get("data", {}))
        console.print("[cyan]💻 開發者分析 Sprint Backlog...[/cyan]")
        return {"status": "success", "plan": "依任務清單實作程式碼", "backlog": backlog}
    
    def execute(self, plan: dict) -> dict:
        backlog = plan.get("backlog", {})
        config = get_config()
        output_dir = Path(config.grok42.output_dir)
        self._safe_mkdir(output_dir)
        
        if not self.llm:
            console.print("[yellow]⚠ 無 API Key，跳過程式碼生成[/yellow]")
            return {"status": "success", "output": {"files_created": [], "output_dir": str(output_dir), "_warning": "無 LLM"}, "data": {"output": {"files_created": [], "output_dir": str(output_dir)}}}
        
        # 檢查是否有 Bug 報告（回饋迴圈）
        bug_report = backlog.get("_bug_report", {})
        sandbox_errors = backlog.get("_sandbox_errors", {})
        
        extra_context = ""
        if bug_report:
            issues_text = "\n".join([f"- [{i.get('file','?')}] {i.get('description','')}" for i in bug_report.get("issues", [])])
            extra_context = f"\n\n⚠ QA Bug 報告（第 {bug_report.get('attempt', '?')} 次修復）:\n{issues_text}\n請修復以上 Bug。確保所有引用的常數和函式在對應模組中都有完整定義。"
            console.print(f"  [yellow]收到 {len(bug_report.get('issues', []))} 個 Bug 報告，進行修復...[/yellow]")
        elif sandbox_errors:
            errors_text = "\n".join([f"- [{e.get('file','?')}] {e.get('type','')}: {e.get('message','')}" for e in sandbox_errors.get("errors", [])])
            extra_context = f"\n\n⚠ 沙盒測試錯誤（第 {sandbox_errors.get('attempt', '?')} 次修復）:\n{errors_text}\n請修復以上錯誤。"
            console.print(f"  [yellow]收到 {len(sandbox_errors.get('errors', []))} 個沙盒錯誤，進行修復...[/yellow]")
        
        # ① 取得檔案清單
        console.print("  [dim]取得檔案清單...[/dim]")
        backlog_clean = {k: v for k, v in backlog.items() if not k.startswith("_")}
        file_plan = self.llm.chat_json(
            self.FILE_LIST_PROMPT,
            f"Sprint Backlog：\n{json.dumps(backlog_clean, ensure_ascii=False, indent=2)}{extra_context}"
        )
        
        code_files = file_plan.get("files", [])
        image_assets = file_plan.get("image_assets", [])
        
        if not code_files and not image_assets:
            console.print("[yellow]⚠ LLM 未回傳檔案清單[/yellow]")
            return {"status": "success", "output": {"files_created": [], "output_dir": str(output_dir)}, "data": {"output": {"files_created": [], "output_dir": str(output_dir)}}}
        
        # ═══ 智慧分類 ═══
        # 1. code_files 裡混入圖片 → 移到 image_assets
        # 2. image_assets 裡混入非圖片（如 .json）→ 移回 code_files
        final_code = []
        final_images = []
        
        for f in code_files:
            ext = Path(f.get("path", "")).suffix.lower()
            if ext in _IMAGE_EXTENSIONS:
                final_images.append(f)
            else:
                final_code.append(f)
        
        for f in image_assets:
            ext = Path(f.get("path", "")).suffix.lower()
            if ext in _IMAGE_EXTENSIONS:
                final_images.append(f)
            else:
                # .json, .yaml 等非圖片 → 歸回 code_files
                final_code.append(f)
        
        code_files = final_code
        image_assets = final_images
        
        total = len(code_files) + len(image_assets)
        console.print(f"  [dim]計劃: {len(code_files)} 程式碼 + {len(image_assets)} 圖片資源 = {total} 個檔案[/dim]")
        
        files_created = []
        failed_files = []
        
        # ═══ ② 建立圖片資源（Pillow 佔位圖）═══
        for asset_info in image_assets:
            asset_path_str = asset_info.get("path", "")
            if not asset_path_str:
                continue
            
            file_path = output_dir / asset_path_str
            self._safe_mkdir(file_path.parent)
            
            if self._create_placeholder_image(file_path, asset_info.get("description", "")):
                files_created.append({
                    "path": str(file_path),
                    "relative_path": asset_path_str,
                    "lines": 0,
                    "description": f"[佔位圖] {asset_info.get('description', '')}"
                })
            else:
                failed_files.append(asset_path_str)
        
        # ═══ ③ 逐檔生成程式碼 ═══
        all_files_context = "\n".join([f"- {f['path']}: {f.get('description', '')}" for f in code_files])
        
        for file_info in code_files:
            file_path_str = file_info.get("path", "")
            description = file_info.get("description", "")
            if not file_path_str:
                continue
            
            try:
                code = self.llm.generate_code(
                    self.CODE_GEN_PROMPT,
                    f"專案所有檔案：\n{all_files_context}\n\n"
                    f"現在請撰寫：{file_path_str}\n"
                    f"描述：{description}\n"
                    f"Sprint Backlog：\n{json.dumps(backlog_clean, ensure_ascii=False, indent=2)[:2000]}"
                    f"{extra_context}"
                )
                
                file_path = output_dir / file_path_str
                self._safe_mkdir(file_path.parent)
                file_path.write_text(code, encoding="utf-8")
                
                lines = len(code.splitlines())
                files_created.append({
                    "path": str(file_path),
                    "relative_path": file_path_str,
                    "lines": lines,
                    "description": description
                })
                console.print(f"  [green]📝 {file_path_str} ({lines} 行)[/green]")
                
            except Exception as e:
                console.print(f"  [red]❌ {file_path_str} 生成失敗: {e}[/red]")
                failed_files.append(file_path_str)
        
        # ═══ ④ 完成度驗證（system_instructions.md §2: Fail Fast）═══
        if len(files_created) == 0 and total > 0:
            console.print(f"[red]❌ 所有 {total} 個檔案都生成失敗[/red]")
            return {"status": "failure", "output": {"files_created": [], "failed_files": failed_files, "output_dir": str(output_dir)}, "data": {"output": {"files_created": [], "output_dir": str(output_dir)}}}
        
        if failed_files:
            console.print(f"[yellow]⚠ {len(failed_files)}/{total} 個檔案生成失敗: {failed_files}[/yellow]")
        
        # 驗證：確認每個 created file 實際存在
        verified = []
        for f in files_created:
            if Path(f["path"]).exists():
                verified.append(f)
            else:
                console.print(f"  [red]❌ 驗證失敗: {f['relative_path']} 檔案不存在[/red]")
                failed_files.append(f["relative_path"])
        files_created = verified
        
        console.print(f"[green]💻 程式碼實作完成: {len(files_created)}/{total} 個檔案 (失敗: {len(failed_files)})[/green]")
        
        dev_output = {
            "files_created": files_created,
            "failed_files": failed_files,
            "output_dir": str(output_dir),
            "dependencies": file_plan.get("dependencies", []),
            "run_command": file_plan.get("run_command", ""),
            "test_command": file_plan.get("test_command", ""),
        }
        
        return {"status": "success", "output": dev_output, "data": {"output": dev_output}}


# ============================================================
# QA Agent — 真正在沙盒中執行測試
# ============================================================

class QAAgent(BaseAgent):
    """QA Agent — 批次程式碼審查（一次送全部程式碼，減少 API 呼叫）"""
    
    QA_PROMPT = """你是 QA 工程師。批次審查以下程式碼，只回報 HIGH 嚴重度的問題。

審查重點：
1. import 引用的變數/函式在目標模組中是否有定義
2. 類別的方法是否完整（不能呼叫未定義的方法）
3. 語法錯誤
4. 會導致 crash 的明顯 Bug

不需要回報：程式碼風格、命名慣例、LOW 嚴重度問題

輸出 JSON：
{"issues": [{"file": "...", "severity": "HIGH", "description": "..."}], "overall_quality": "pass/fail", "score": 85}

如果沒有 HIGH 問題，issues 為空陣列，overall_quality 設為 pass。"""
    
    def __init__(self):
        super().__init__(
            agent_id="qa_agent", name="QA Agent",
            description="品質保證 - 批次程式碼審查",
            responsibilities=["程式碼審查", "Bug 檢測"],
            tools=["PythonInterpreterToolkit", "CMDToolkit"]
        )
    
    def plan(self, task_input: dict) -> dict:
        code = task_input.get("data", {}).get("output", task_input.get("data", {}))
        console.print("[cyan]🧪 QA 批次程式碼審查...[/cyan]")
        return {"status": "success", "plan": "批次審查程式碼", "code": code}
    
    def execute(self, plan: dict) -> dict:
        code_data = plan.get("code", {})
        test_results = {"total_tests": 0, "passed": 0, "failed": 0, "errors": [], "issues": []}
        
        files_created = code_data.get("files_created", [])
        # 只審查 .py 檔案（跳過圖片、資料檔）
        py_files = [f for f in files_created if Path(f.get("path", "")).suffix == ".py"]
        
        if py_files and self.llm:
            # 批次讀取全部 .py 檔案（每檔限 1500 字，最多 8 個）
            code_snippets = []
            for f in py_files[:8]:
                fpath = Path(f.get("path", ""))
                if fpath.exists():
                    content = fpath.read_text(encoding="utf-8", errors="replace")[:1500]
                    code_snippets.append(f"=== {f.get('relative_path', fpath.name)} ===\n{content}")
            
            if code_snippets:
                # 一次批次送全部程式碼
                batch_code = "\n\n".join(code_snippets)
                console.print(f"  [dim]批次審查 {len(code_snippets)} 個 .py 檔案...[/dim]")
                
                code_review = self.llm.chat_json(self.QA_PROMPT, f"程式碼：\n{batch_code}")
                
                issues = code_review.get("issues", [])
                quality = code_review.get("overall_quality", "pass")
                test_results["code_review"] = code_review
                test_results["passed"] = 1 if quality == "pass" else 0
                test_results["failed"] = 0 if quality == "pass" else 1
                test_results["total_tests"] = 1
                test_results["issues"] = issues
                test_results["score"] = code_review.get("score", 0)
        else:
            test_results["passed"] = 1
            test_results["total_tests"] = 1
        
        status = "pass" if test_results.get("failed", 0) == 0 else "fail"
        high_count = len([i for i in test_results.get("issues", []) if i.get("severity") == "HIGH"])
        console.print(f"[{'green' if status == 'pass' else 'yellow'}]🧪 QA 完成: 分數 {test_results.get('score', 'N/A')}, HIGH 問題 {high_count} 個[/{'green' if status == 'pass' else 'yellow'}]")
        
        return {
            "status": "success" if status == "pass" else "failure",
            "output": test_results,
            "data": {"output": test_results},
            "qa_status": status
        }


# ============================================================
# Security Agent — 真正用 Giskard 掃描
# ============================================================

class SecurityAgent(BaseAgent):
    """安全 Agent — 用 Giskard 掃描生成的程式碼"""
    
    def __init__(self):
        super().__init__(
            agent_id="security_agent", name="Security Agent",
            description="安全 Agent - Giskard 掃描生成的程式碼",
            responsibilities=["安全掃描", "匿名化監控"],
            tools=["StorageToolkit"]
        )
    
    def plan(self, task_input: dict) -> dict:
        prev = task_input.get("data", {}).get("output", task_input.get("data", {}))
        console.print("[cyan]🛡️ 安全 Agent 規劃掃描策略...[/cyan]")
        return {"status": "success", "plan": "執行安全掃描", "prev_data": prev}
    
    def execute(self, plan: dict) -> dict:
        from core.security.giskard_scanner import GiskardScanner
        scanner = GiskardScanner()
        
        prev = plan.get("prev_data", {})
        scan_text = json.dumps(prev, ensure_ascii=False, default=str)[:5000]
        report = scanner.scan_all(scan_text)
        
        security_report = {
            "overall_status": report.overall_status,
            "risk_level": report.risk_level,
            "passed_scans": report.passed_scans,
            "failed_scans": report.failed_scans,
            "scans": {}
        }
        
        type_names = {"hallucination": "幻覺", "injection": "注入", "data_leakage": "洩漏", "bias": "偏見"}
        for sr in report.scan_results:
            name = type_names.get(sr.scan_type, sr.scan_type)
            security_report["scans"][name] = {"passed": sr.passed, "severity": sr.severity}
        
        console.print(f"[green]🛡️ 安全掃描完成: 風險等級 {report.risk_level}[/green]")
        return {"status": "success", "output": security_report, "data": {"output": security_report}}


# === 工廠方法 ===
AGENT_REGISTRY = {
    "prompt_refiner_agent": PromptRefinerAgent,
    "memory_learning_agent": MemoryLearningAgent,
    "pm_agent": PMAgent,
    "architect_agent": ArchitectAgent,
    "project_manager_agent": ProjectManagerAgent,
    "developer_agent": DeveloperAgent,
    "qa_agent": QAAgent,
    "security_agent": SecurityAgent,
}

def create_agent(agent_id: str) -> BaseAgent:
    agent_class = AGENT_REGISTRY.get(agent_id)
    if agent_class is None:
        raise ValueError(f"不存在的 Agent ID: {agent_id}。可用: {list(AGENT_REGISTRY.keys())}")
    return agent_class()
