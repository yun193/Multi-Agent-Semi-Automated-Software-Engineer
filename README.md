# 🤖 半自動軟體工程師 v2

> **輸入一行需求，AI 自動完成從需求分析到程式碼交付的完整軟體工程流程。**

[![Python](https://img.shields.io/badge/Python-3.12+-blue?logo=python)](https://www.python.org/)
[![Gemini](https://img.shields.io/badge/LLM-Gemini_2.0_Flash-4285F4?logo=google)](https://ai.google.dev/)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit)](https://streamlit.io/)
[![License](https://img.shields.io/badge/License-MIT-green)](LICENSE)

---

## 📖 簡介

本系統是一個**多 Agent 協作的半自動軟體工程平台**，整合三大 Agent 框架概念：

| 框架 | 角色 | 功能 | GitHub |
|------|------|------|--------|
| **EvoAgentX** | 🧠 外層大腦 | TextGrad Prompt 自動優化 + 記憶學習 + 自我演進迴圈 | [EvoAgentX/EvoAgentX](https://github.com/EvoAgentX/EvoAgentX) |
| **CrewAI** | ⚙️ 中層引擎 | 3 個 Crew 團隊（規劃/開發/品保）事件驅動協作 | [crewAIInc/crewAI](https://github.com/crewAIInc/crewAI) |
| **SWE-Agent** | 🔧 底層除錯 | 沙盒語法測試 + LLM Patch 自動修復 + 實機驗證 | [princeton-nlp/SWE-agent](https://github.com/princeton-nlp/SWE-agent) |

### 其他參考框架

| 框架 | 用途 | GitHub |
|------|------|--------|
| **MetaGPT** | DAG 多 Agent 協作概念 | [geekan/MetaGPT](https://github.com/geekan/MetaGPT) |
| **Giskard** | LLM 安全掃描概念 | [Giskard-AI/giskard](https://github.com/Giskard-AI/giskard) |
| **Scrapling** | 智慧爬取引擎概念 | [D4Vinci/Scrapling](https://github.com/D4Vinci/Scrapling) |
| **ChatDev** | MacNet DAG 路由概念 | [OpenBMB/ChatDev](https://github.com/OpenBMB/ChatDev) |
| **PentestGPT** | 沙盒隔離策略概念 | [GreyDGL/PentestGPT](https://github.com/GreyDGL/PentestGPT) |

> **注意**：以上框架為架構設計時的概念參考，核心邏輯均為本專案自寫模組，不需安裝這些框架即可運行。

---

## 🏗️ 為何選擇這些架構？

### 三層框架設計理念

傳統 AI 程式碼生成工具（如 GitHub Copilot）只做「單次生成 → 交付」，無法：
- ❌ 自動評估生成品質並改進
- ❌ 多角色分工（PM、架構師、開發者各司其職）
- ❌ 對生成的程式碼做語法驗證和安全掃描

本系統用**三層架構**解決這些問題：

```
┌─────────────────────────────────────────────────────┐
│  EvoAgentX（外層大腦）                               │
│  「生成的結果不夠好？自動優化 Prompt 重跑」            │
│  ┌─────────────────────────────────────────────────┐ │
│  │  CrewAI（中層引擎）                              │ │
│  │  「8 個 Agent 像真實團隊一樣分工協作」              │ │
│  │  ┌─────────────────────────────────────────────┐ │ │
│  │  │  SWE-Agent（底層除錯）                       │ │ │
│  │  │  「生成的程式碼有 Bug？沙盒測試 + 自動修復」    │ │ │
│  │  └─────────────────────────────────────────────┘ │ │
│  └─────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────┘
```

### 每個框架的選用理由

#### 🧠 EvoAgentX — 自我演進（外層）

| | 說明 |
|---|---|
| **解決什麼問題** | LLM 單次生成的品質不穩定，同一個 Prompt 可能得到好或壞的結果 |
| **核心概念** | 借鑒深度學習的「梯度下降」，用 LLM 分析 Prompt 弱項並迭代優化（TextGrad） |
| **如果不用** | 只能靠人類手動調 Prompt、重跑，無法自動提升品質 |
| **在系統中的作用** | ① TextGrad 分析 Prompt 弱項 → ② 從長期記憶檢索歷史成功 Pattern → ③ 五維評估（完整度/正確性/品質/安全/覆蓋率）→ ④ 未達標自動重跑 |
| **自寫模組** | `workflows/evo_optimizer.py` — 完整實作 TextGrad + Evaluator + AFlow + 記憶學習 |

#### ⚙️ CrewAI — 多 Agent 團隊（中層）

| | 說明 |
|---|---|
| **解決什麼問題** | 軟體工程不是一個人能做完的，需要 PM、架構師、開發者、QA 分工 |
| **核心概念** | 將 Agent 組成 Crew（團隊），每個 Crew 有明確職責，用事件驅動控制流程 |
| **如果不用** | 只有一個 LLM 從頭做到尾，無法做到需求分析、架構設計、程式碼生成、品質審查的分離 |
| **在系統中的作用** | Crew 1（PM→Architect 做規劃）→ Crew 2（PjM→Developer 做開發）→ Crew 3（QA→Security 做品保）。品保失敗會回饋 Crew 2 重做，最多 3 次 |
| **自寫模組** | `workflows/crewai_orchestrator.py` — 完整實作 3 Crew 事件驅動 + Pydantic 狀態管理 + 失敗回饋迴圈 |

#### 🔧 SWE-Agent — 沙盒除錯（底層）

| | 說明 |
|---|---|
| **解決什麼問題** | LLM 生成的程式碼常有語法錯誤（缺少 import、拼寫錯誤、縮排問題） |
| **核心概念** | 用 `py_compile` 在沙盒中真正編譯生成的 .py 檔案，發現錯誤後呼叫 LLM 生成修復 Patch |
| **如果不用** | 交付的程式碼可能根本跑不起來，使用者需要自己除錯 |
| **在系統中的作用** | ① 掃描 output/ 所有 .py → ② py_compile 語法測試 → ③ 錯誤分類 → ④ LLM Patch 修復 → ⑤ 驗證 → ⑥ 實機執行 main.py 測試 |
| **自寫模組** | `workflows/swe_debugger.py` — 完整實作語法測試 + LLM 修復 + 重試 + 實機 demo |

#### 🔒 Giskard — 安全掃描

| | 說明 |
|---|---|
| **解決什麼問題** | LLM 可能生成含敏感資訊洩漏、Prompt 注入漏洞、幻覺內容的程式碼 |
| **在系統中的作用** | Security Agent 用 4 維掃描檢查所有 Agent 的輸出：幻覺偵測（假 URL/版本號）、Prompt 注入（ignore instructions 等）、資訊洩漏（API key/密碼外露）、偏見檢測 |
| **自寫模組** | `core/security/giskard_scanner.py` |

#### 🌐 Scrapling — 爬取引擎 + MCP Server

| | 說明 |
|---|---|
| **解決什麼問題** | Agent 需要「閱讀網頁」來查看外部文件、API 規格、技術文章等參考資料 |
| **在系統中的作用** | ① `ScraplingEngine.fetch(url)` — 爬取網頁 → 移除 HTML/JS/CSS → 提取純文字 → 壓縮到 Token 限制以內。② `MCPServer.fetch_for_agent(url)` — 將爬取結果包裝為 Agent 可直接使用的結構化格式（標題 + 純文字 + Token 計數），附帶 URL 快取避免重複爬取。**簡單說：讓 Agent 能上網查資料。** |
| **自寫模組** | `toolkits/scraping_tools.py` |

#### 🔀 ChatDev MacNet — DAG 路由

| | 說明 |
|---|---|
| **解決什麼問題** | 多個 Agent 互相呼叫時可能陷入無窮迴圈（A 呼叫 B → B 呼叫 A → ...） |
| **在系統中的作用** | 用有向無環圖 (DAG) 規範 Agent 的呼叫順序（YAML 配置），確保任務交接有固定方向，加上最大重試次數保護 |
| **自寫模組** | `core/dag_router.py` |

### 核心流程

```
使用者需求
    ↓
① 匿名化（遮罩敏感資料）
    ↓
② EvoAgentX 自我演進迴圈
    ├── TextGrad 分析 + Prompt 優化
    ├── Prompt Memory 歷史學習
    ├── CrewAI 3 Crew 團隊協作
    │    ├── Crew 1 (規劃): PM → Architect
    │    ├── Crew 2 (開發): ProjectManager → Developer
    │    └── Crew 3 (品保): QA → Security ←→ Crew 2 (失敗回饋)
    ├── SWE-Agent 沙盒除錯 + 自動修復
    ├── Evaluator 五維評估
    └── 未達標 → TextGrad 優化 → 重跑
    ↓
③ 記憶學習存儲（長期記憶）
    ↓
④ ✅ 完整交付物輸出
```

### 七個 Agent 角色

| # | Agent | 說明 | 呼叫 LLM |
|---|-------|------|----------|
| 1 | **Prompt Refiner** | 語義分析 + Prompt 結構化修飾 | ❌ 規則引擎 |
| 2 | **Memory Learning** | 從長期記憶檢索歷史經驗 | ❌ 記憶檢索 |
| 3 | **PM Agent** | 需求分析 → PRD 產出 | ✅ Gemini |
| 4 | **Architect Agent** | 系統設計 + architecture.md + plan.md | ✅ Gemini |
| 5 | **Project Manager** | 任務拆解 → Sprint Backlog | ✅ Gemini |
| 6 | **Developer Agent** | 逐檔程式碼生成（含圖片佔位圖） | ✅ Gemini |
| 7 | **QA Agent** | 批次程式碼審查 | ✅ Gemini |
| 8 | **Security Agent** | Giskard 安全掃描（幻覺/注入/洩漏/偏見） | ❌ 規則引擎 |

---

## 🚀 快速開始

### 1. 環境準備

```bash
# 克隆專案
git clone https://github.com/your-username/Remix-Agent.git
cd Remix-Agent/version2

# 建立虛擬環境
python -m venv venv
# Windows:
venv\Scripts\activate
# macOS/Linux:
source venv/bin/activate

# 安裝依賴
pip install -r requirements.txt
```

### 2. 設定 API Key

```bash
# 複製範本
cp .env.example .env

# 編輯 .env，填入你的 Gemini API Key
# 取得方式：https://aistudio.google.com/apikey
```

`.env` 內容：
```env
GEMINI_API_KEY="your-gemini-api-key-here"
```

### 3. 啟動

提供三種使用方式：

#### 🌐 Web UI（推薦）

```bash
streamlit run ui_app.py
```

開啟 http://localhost:8501，輸入需求即可看到即時執行日誌。

#### 💻 互動式 Shell

```bash
python shell.py
```

支援指令：`help`、`demo`、`debug <錯誤>`、`scan <文字>`、`mask <文字>`、`memory`、`status`

#### 🐍 Python API / 單次執行

```bash
# 直接傳入需求
python main.py "建立一個使用者驗證系統含 JWT 和 RBAC"

# 執行內建示範
python main.py --demo
```

---

## 📁 專案結構

```
version2/
├── main.py                     # 主程式入口（CLI 單次執行）
├── shell.py                    # 互動式 Shell
├── ui_app.py                   # Streamlit Web UI
├── requirements.txt            # Python 依賴
├── system_instructions.md      # AI 系統指令（5 層安全規範）
├── .env.example                # 環境變數範本
├── .gitignore                  # Git 排除規則
│
├── agents/                     # Agent 定義
│   ├── base_agent.py           #   基類：plan → execute → review
│   └── role_agents.py          #   8 個角色 Agent 實作
│
├── config/                     # 設定
│   ├── settings.py             #   Pydantic 全域設定（Singleton）
│   └── agent_roles.yaml        #   DAG Pipeline 與角色定義
│
├── core/                       # 核心模組
│   ├── llm_client.py           #   Gemini API 客戶端（Singleton）
│   ├── dag_router.py           #   DAG 路由引擎（防無窮迴圈）
│   ├── memory/
│   │   ├── short_term.py       #     短期記憶（Session deque）
│   │   └── long_term.py        #     長期記憶（JSON 持久化）
│   ├── sandbox/
│   │   └── executor.py         #     沙盒執行（Python + Docker）
│   └── security/
│       ├── anonymizer.py       #     匿名化（遮罩/還原）
│       ├── giskard_scanner.py  #     安全掃描（4 維度）
│       └── hitl_gate.py        #     HITL 人類審批閘道
│
├── toolkits/                   # 工具接口層
│   ├── base_tools.py           #   Storage/CMD/Request/Browser/DB/Faiss
│   └── scraping_tools.py       #   Scrapling 爬取引擎 + MCP Server
│
├── workflows/                  # 工作流編排
│   ├── unified_pipeline.py     #   統一入口（串接三框架）
│   ├── evo_optimizer.py        #   EvoAgentX 自我演進引擎
│   ├── crewai_orchestrator.py  #   CrewAI 3 Crew 事件驅動編排
│   ├── swe_debugger.py         #   SWE-Agent 沙盒除錯器
│   └── metagpt_pipeline.py     #   MetaGPT DAG 流水線（備用）
│
├── tests/                      # 測試
│   ├── test_phase1.py
│   ├── test_phase2.py
│   ├── test_phase3.py
│   └── test_phase4.py
│
├── data/                       # 執行資料（.gitignore 排除）
│   └── long_term_memory.json   #   長期記憶持久化
│
└── output/                     # Agent 生成產出（.gitignore 排除）
```

---

## 🛠️ 技術棧

| 類別 | 技術 |
|------|------|
| **LLM** | Google Gemini 2.0 Flash（透過 `google-genai`） |
| **資料模型** | Pydantic v2（全專案 BaseModel 驗證） |
| **Web UI** | Streamlit（即時日誌、Token 統計） |
| **CLI** | Rich（Panel / Table / Progress / Panel） |
| **DAG 路由** | 自建 DAGRouter（YAML 配置 + 回饋迴圈 + 重試保護） |
| **記憶系統** | 短期（deque）+ 長期（JSON 持久化） |
| **沙盒** | subprocess + Docker（py_compile 語法檢查） |
| **安全** | 匿名化 + Giskard 4 維掃描 + HITL 審批 |

---

## 🔒 安全機制

本系統遵循 `system_instructions.md` 五層安全規範：

1. **匿名化** — 輸入自動遮罩敏感資料（API Key、密碼、Email），輸出自動還原
2. **Giskard 掃描** — 四維度安全掃描：幻覺偵測、Prompt 注入、資訊洩漏、偏見檢測
3. **HITL 審批** — 高風險操作需人類審批，低風險自動放行
4. **沙盒隔離** — 程式碼在受控環境執行（支援 Docker 隔離）
5. **DAG 防迴圈** — 最大重試次數保護，防止 Agent 無窮迴圈

---

## 📊 套件依賴說明

本專案僅需 **8 個 pip 套件**，所有 AI 框架邏輯均為自寫模組：

| 套件 | 用途 | 使用位置 |
|------|------|----------|
| `google-genai` | Gemini API 客戶端 | `core/llm_client.py` |
| `python-dotenv` | 載入 `.env` 環境變數 | `ui_app.py`, `core/llm_client.py` |
| `pydantic>=2.0` | 資料模型驗證 | 全專案（BaseModel） |
| `pyyaml` | YAML 設定檔解析 | `core/dag_router.py` |
| `rich` | 終端美化輸出 | 全專案（Console） |
| `streamlit` | Web UI 介面 | `ui_app.py` |
| `requests` | HTTP 客戶端 | `toolkits/` |
| `Pillow` | 圖片佔位圖生成 | `agents/role_agents.py` |

### 自寫模組 vs 參考框架

以下列出本專案**自寫模組**與其**概念參考來源**：

| 自寫模組 | 功能 | 參考框架 |
|----------|------|----------|
| `workflows/evo_optimizer.py` | TextGrad + 記憶學習 + 自我演進迴圈 | [EvoAgentX](https://github.com/EvoAgentX/EvoAgentX) |
| `workflows/crewai_orchestrator.py` | 3 Crew 事件驅動協作 + 失敗回饋 | [CrewAI](https://github.com/crewAIInc/crewAI) |
| `workflows/swe_debugger.py` | 沙盒語法測試 + LLM 自動修復 | [SWE-Agent](https://github.com/princeton-nlp/SWE-agent) |
| `core/security/giskard_scanner.py` | 4 維安全掃描（幻覺/注入/洩漏/偏見） | [Giskard](https://github.com/Giskard-AI/giskard) |
| `toolkits/scraping_tools.py` | 智慧爬取 + Token 優化 | [Scrapling](https://github.com/D4Vinci/Scrapling) |
| `core/dag_router.py` | DAG 路由（防無窮迴圈） | [ChatDev MacNet](https://github.com/OpenBMB/ChatDev) |

> **這些框架不需安裝**，本專案已根據其核心概念完整自行實作。

---

## 📝 環境變數

| 變數名 | 必填 | 說明 |
|--------|------|------|
| `GEMINI_API_KEY` | ✅ | Google Gemini API 金鑰 |

---

## 🧪 測試

```bash
# 執行所有測試
pytest tests/ -v

# 執行特定階段測試
pytest tests/test_phase1.py -v
```

---

## 📄 授權

MIT License

---

## 🔮 下一步深化建議

1. **真正整合 EvoAgentX SDK** — 將 `evo_optimizer.py` 的自寫邏輯替換為 EvoAgentX 官方 API，獲得更強大的 Prompt 演進能力
2. **WebSocket 即時串流** — 目前 Streamlit 使用 `st.status` 模擬即時日誌，可升級為 WebSocket 實現真正的 token-by-token 串流
3. **多模型支援** — 擴展 `LLMClient` 支援 OpenAI / Claude / 本地模型，讓使用者選擇 LLM 後端
