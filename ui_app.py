"""
Streamlit Web UI — 半自動軟體工程師 v2

三框架整合版：
  - EvoAgentX（自我演進迴圈 + Prompt 優化 + 記憶學習）
  - CrewAI（3 Crew 團隊協作）
  - SWE-Agent（沙盒除錯 + LLM Patch）

遵循 system_instructions.md 第 2 條：錯誤處理的明確化
"""
import sys
import os
import traceback
from pathlib import Path
from datetime import datetime

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent)

from dotenv import load_dotenv
env_path = Path(project_root) / ".env"
load_dotenv(dotenv_path=env_path, override=True)

if project_root not in sys.path:
    sys.path.insert(0, project_root)

import streamlit as st

st.set_page_config(
    page_title="半自動軟體工程師 v2",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main-header {
        background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
        padding: 1.5rem 2rem;
        border-radius: 12px;
        color: white;
        margin-bottom: 1.5rem;
    }
    .main-header h1 { color: white; margin: 0; font-size: 1.8rem; }
    .main-header p { color: rgba(255,255,255,0.8); margin: 0.3rem 0 0 0; font-size: 0.9rem; }
    .log-container {
        background: #0e1117;
        border: 1px solid #21262d;
        border-radius: 8px;
        padding: 1rem;
        max-height: 600px;
        overflow-y: auto;
        font-family: 'Consolas', 'Monaco', monospace;
        font-size: 0.82rem;
        line-height: 1.6;
    }
    .log-info { color: #58a6ff; }
    .log-success { color: #3fb950; }
    .log-warn { color: #d29922; }
    .log-error { color: #f85149; }
    .log-dim { color: #8b949e; }
    .log-stage { color: #d2a8ff; font-weight: bold; font-size: 0.9rem; margin-top: 4px; }
    .fw-badge {
        display: inline-block; padding: 2px 8px; border-radius: 4px;
        font-size: 0.75rem; font-weight: bold; margin: 2px 0;
    }
    .fw-on { background: #238636; color: white; }
    .fw-off { background: #da3633; color: white; }
</style>
""", unsafe_allow_html=True)

# 初始化
if "history" not in st.session_state:
    st.session_state.history = []
if "last_result" not in st.session_state:
    st.session_state.last_result = None
if "system_log" not in st.session_state:
    st.session_state.system_log = []
# 用於 st.status 即時渲染的全域容器
if "_live_container" not in st.session_state:
    st.session_state._live_container = None

LOG_ICONS = {"INFO": "ℹ️", "SUCCESS": "✅", "WARN": "⚠️", "ERROR": "❌", "STAGE": "▶️", "DIM": "⋯"}
LOG_COLORS = {"INFO": "blue", "SUCCESS": "green", "WARN": "orange", "ERROR": "red", "STAGE": "violet", "DIM": "gray"}

def add_log(level: str, message: str):
    """即時日誌 — 同時寫入 session_state 和 live container"""
    timestamp = datetime.now().strftime("%H:%M:%S")
    entry = {"time": timestamp, "level": level, "message": message}
    st.session_state.system_log.append(entry)
    
    # 即時寫入 st.status 容器
    container = st.session_state.get("_live_container")
    if container is not None:
        icon = LOG_ICONS.get(level, "")
        if level == "STAGE":
            container.markdown(f"**{icon} `[{timestamp}]` {message}**")
        elif level == "ERROR":
            container.error(f"`[{timestamp}]` {message}")
        elif level == "WARN":
            container.warning(f"`[{timestamp}]` {message}")
        elif level == "SUCCESS":
            container.success(f"`[{timestamp}]` {message}")
        else:
            container.caption(f"{icon} `[{timestamp}]` {message}")


def render_log_html():
    """靜態日誌渲染（pipeline 完成後用）"""
    if not st.session_state.system_log:
        return
    css_map = {"INFO": "log-info", "SUCCESS": "log-success", "WARN": "log-warn", "ERROR": "log-error", "STAGE": "log-stage", "DIM": "log-dim"}
    html = ""
    for e in st.session_state.system_log:
        css = css_map.get(e["level"], "log-info")
        icon = LOG_ICONS.get(e["level"], "")
        html += f'<div class="{css}">[{e["time"]}] {icon} {e["message"]}</div>'
    st.markdown(f'<div class="log-container">{html}</div>', unsafe_allow_html=True)


def run_pipeline(requirement: str, max_iterations: int = 3, target_score: float = 0.85,
                  model_name: str = "gemini-2.0-flash"):
    st.session_state.system_log = []
    
    # 確保 LLMClient 使用選定的模型
    from core.llm_client import LLMClient
    LLMClient.reset()
    LLMClient.get_instance(model_name=model_name)
    
    from workflows.unified_pipeline import UnifiedPipeline
    pipeline = UnifiedPipeline()
    result = pipeline.run(
        requirement,
        log_callback=add_log,
        max_evo_iterations=max_iterations,
        target_score=target_score
    )
    
    return result


# ══════════════════════════════════════════
# 側邊欄
# ══════════════════════════════════════════
with st.sidebar:
    # --- 框架狀態 ---
    st.markdown("### 🔧 框架狀態")
    
    fw_checks = {
        "EvoAgentX": False,
        "CrewAI": False,
        "SWE-Agent": False,
    }
    try:
        from workflows.evo_optimizer import EvoOptimizer  # noqa: F401
        fw_checks["EvoAgentX"] = True
    except ImportError:
        pass
    try:
        from workflows.crewai_orchestrator import CrewAIOrchestrator  # noqa: F401
        fw_checks["CrewAI"] = True
    except ImportError:
        pass
    try:
        from workflows.swe_debugger import SWEDebugger  # noqa: F401
        fw_checks["SWE-Agent"] = True
    except ImportError:
        pass
    
    for name, ok in fw_checks.items():
        cls = "fw-on" if ok else "fw-off"
        icon = "✅" if ok else "⚠️"
        st.markdown(f'<span class="fw-badge {cls}">{icon} {name}</span>', unsafe_allow_html=True)
    
    st.divider()
    
    # --- 執行流程 ---
    st.markdown("### 📊 執行流程")
    stages = [
        "① 🔒 匿名化",
        "② 🧠 EvoAgentX 演進迴圈",
        "  ├ TextGrad Prompt 分析+優化",
        "  ├ Prompt Memory 歷史學習",
        "  ├ ⚙️ CrewAI 3 Crew 協作",
        "  │  ├ Crew 1: PM → Architect",
        "  │  ├ Crew 2: PjM → Developer",
        "  │  └ Crew 3: QA → Security ←→ Crew 2",
        "  ├ 🔧 SWE-Agent 沙盒除錯",
        "  ├ 📊 Evaluator 五維評估",
        "  └ ↺ 未達標? TextGrad → 重跑",
        "③ 🧠 記憶學習存儲",
        "④ ✅ 完成"
    ]
    for s in stages:
        st.caption(s)
    
    st.divider()
    
    # --- 設定 ---
    st.markdown("### ⚙️ 設定")
    api_key_set = bool(os.getenv("GEMINI_API_KEY", ""))
    if api_key_set:
        st.success("🔑 GEMINI_API_KEY 已設定")
    else:
        st.error("🔑 GEMINI_API_KEY 未設定")
        st.caption("請設定: `set GEMINI_API_KEY=金鑰`")
    
    # ── 模型選擇 ──
    GEMINI_MODELS = {
        "gemini-2.0-flash": "⚡ Gemini 2.0 Flash（快速，推薦）",
        "gemini-2.0-flash-lite": "💨 Gemini 2.0 Flash-Lite（最快，輕量）",
        "gemini-2.5-flash": "🔥 Gemini 2.5 Flash（新一代快速）",
        "gemini-2.5-pro": "🏆 Gemini 2.5 Pro（高品質）",
        "gemini-3-flash-preview": "🚀 Gemini 3 Flash Preview（最新快速）",
        "gemini-3-pro-preview": "💎 Gemini 3 Pro Preview（最新高品質）",
        "gemini-3.1-pro-preview": "👑 Gemini 3.1 Pro Preview（最強模型）",
        "gemini-3.1-flash-lite-preview": "⚡ Gemini 3.1 Flash-Lite（超輕量最新）",
    }
    
    # 初始化 session_state
    if "selected_model" not in st.session_state:
        st.session_state.selected_model = "gemini-2.0-flash"
    
    selected_model = st.selectbox(
        "🤖 Gemini 模型",
        options=list(GEMINI_MODELS.keys()),
        format_func=lambda x: GEMINI_MODELS[x],
        index=list(GEMINI_MODELS.keys()).index(st.session_state.selected_model),
        help="切換不同 Gemini 模型版本。Pro 品質更高但速度較慢，Flash 速度快。",
    )
    
    # 模型切換時同步到 LLMClient
    if selected_model != st.session_state.selected_model:
        st.session_state.selected_model = selected_model
        try:
            from core.llm_client import LLMClient
            if LLMClient._instance is not None:
                LLMClient._instance.set_model(selected_model)
        except Exception:
            pass
        st.toast(f"✅ 已切換至 {GEMINI_MODELS[selected_model]}", icon="🤖")
    
    max_iterations = st.slider("最大演進輪數", 1, 5, 3, help="EvoAgentX TextGrad 迭代次數")
    target_score = st.slider("目標分數", 0.5, 1.0, 0.85, 0.05, help="達到此分數即停止演進")
    
    st.caption(f"🤖 當前模型: `{selected_model}`")
    st.caption("半自動軟體工程師 v2 — 三框架整合")
    
    # ── Token 使用量 ──
    st.markdown("### 📊 Token 使用量")
    tu = st.session_state.get("token_usage", {})
    tc1, tc2 = st.columns(2)
    tc1.metric("Prompt", f"{tu.get('prompt_tokens', 0):,}")
    tc2.metric("Completion", f"{tu.get('completion_tokens', 0):,}")
    tc3, tc4 = st.columns(2)
    tc3.metric("Total", f"{tu.get('total_tokens', 0):,}")
    tc4.metric("API Calls", f"{tu.get('api_calls', 0)}")


# ══════════════════════════════════════════
# 頁首
# ══════════════════════════════════════════
st.markdown("""
<div class="main-header">
    <h1>🤖 半自動軟體工程師 v2</h1>
    <p>EvoAgentX 自我演進 → CrewAI 3 Crew 協作 → SWE-Agent 沙盒除錯 → 完整交付</p>
</div>
""", unsafe_allow_html=True)


# ══════════════════════════════════════════
# 主要內容
# ══════════════════════════════════════════
requirement = st.text_area(
    "輸入你的需求",
    placeholder="範例：建立一個 Python 小精靈遊戲...",
    height=100
)

if st.button("🚀 開始執行", type="primary", use_container_width=True):
    if not requirement.strip():
        st.warning("⚠ 請輸入需求。")
    elif not os.getenv("GEMINI_API_KEY", ""):
        st.error("❌ 請先設定 GEMINI_API_KEY 環境變數。\n\n`set GEMINI_API_KEY=你的金鑰`")
    else:
        # 使用 st.status 即時顯示日誌（而不是 st.spinner 阻塞 UI）
        with st.status("🚀 執行中... EvoAgentX → CrewAI → SWE-Agent", expanded=True) as status_container:
            st.session_state._live_container = status_container
            
            result = run_pipeline(
                requirement.strip(),
                max_iterations=max_iterations,
                target_score=target_score,
                model_name=st.session_state.get("selected_model", "gemini-2.0-flash"),
            )
            
            st.session_state._live_container = None
            st.session_state.last_result = result
            st.session_state.history.append({
                "requirement": requirement.strip()[:60],
                "status": result.get("status", "unknown"),
                "elapsed": result.get("elapsed_seconds", 0),
            })
            
            if result.get("status") in ("success", "partial"):
                status_container.update(label="✅ 執行完成", state="complete", expanded=False)
            else:
                status_container.update(label="❌ 執行失敗", state="error", expanded=True)


# ══════════════════════════════════════════
# 完整系統日誌（可展開查看）
# ══════════════════════════════════════════
if st.session_state.system_log:
    with st.expander("📋 完整系統日誌", expanded=False):
        render_log_html()


# ══════════════════════════════════════════
# 執行結果
# ══════════════════════════════════════════
if st.session_state.last_result:
    result = st.session_state.last_result
    st.divider()
    
    status = result.get("status", "unknown")
    
    if status in ("success", "partial"):
        st.markdown("### ✅ 執行結果" if status == "success" else "### ⚠ 部分完成")
        
        evo = result.get("evolution", {})
        
        cols = st.columns(5)
        cols[0].metric("狀態", "✅ 成功" if status == "success" else "⚠ 部分")
        cols[1].metric("耗時", f"{result.get('elapsed_seconds', 0)}s")
        cols[2].metric("演進輪數", f"{evo.get('iterations', 0)}")
        cols[3].metric("最佳分數", f"{evo.get('best_score', 0):.3f}")
        
        files = result.get("files_created", [])
        cols[4].metric("生成檔案", f"{len(files)} 個")
        
        # Token 使用量
        tu = result.get("token_usage", {})
        if tu:
            st.session_state.token_usage = tu
            st.markdown("**📊 Gemini API Token 使用量：**")
            tc = st.columns(4)
            tc[0].metric("Prompt Tokens", f"{tu.get('prompt_tokens', 0):,}")
            tc[1].metric("Completion Tokens", f"{tu.get('completion_tokens', 0):,}")
            tc[2].metric("Total Tokens", f"{tu.get('total_tokens', 0):,}")
            tc[3].metric("API Calls", f"{tu.get('api_calls', 0)}")
        
        # 演進歷史
        evo_history = evo.get("history", [])
        if evo_history:
            st.markdown("**演進趨勢：**")
            scores = [f"第{h['iteration']}輪: {h['overall_score']:.3f}" for h in evo_history]
            st.info(" → ".join(scores))
        
        # QA 結果
        qa = result.get("qa", {})
        if qa:
            score = qa.get("score", "N/A")
            st.info(f"QA 分數: {score}")
        
        # 安全結果
        sec = result.get("security", {})
        if sec:
            risk = sec.get("risk_level", "N/A")
            st.info(f"安全風險: {risk}")
        
        # 檔案清單
        if files:
            st.markdown("**生成的檔案：**")
            for f in files:
                rpath = f.get('relative_path', f.get('path', '?'))
                st.code(f"{rpath} ({f.get('lines', '?')} 行) — {f.get('description', '')}")
        
        st.markdown(f"**輸出目錄：** `{result.get('output_dir', 'N/A')}`")
        
        # ━━━ 實機執行畫面 ━━━
        demo = result.get("demo_output", {})
        if demo:
            st.divider()
            st.markdown("### 🖥️ 實機執行畫面")
            
            demo_status = demo.get("status", "unknown")
            entry = demo.get("entry_point", "?")
            
            if demo_status == "success":
                st.success(f"✅ 程式執行成功 — 入口: `{entry}`")
            elif demo_status == "timeout_interactive":
                st.info(f"⏱️ 互動式程式已確認可啟動 — 入口: `{entry}`")
            elif demo_status == "runtime_error":
                st.error(f"❌ 程式執行失敗 — 入口: `{entry}`")
            else:
                st.warning(f"⚠ 狀態: {demo_status} — 入口: `{entry}`")
            
            stdout = demo.get("stdout", "")
            stderr = demo.get("stderr", "")
            
            if stdout:
                st.markdown("**📺 程式輸出：**")
                st.code(stdout, language="text")
            
            if stderr and demo_status not in ("success", "timeout_interactive"):
                st.markdown("**⚠ 錯誤輸出：**")
                st.code(stderr, language="text")        
        # 最終 Prompt
        final_prompt = result.get("final_prompt", "")
        if final_prompt and final_prompt != result.get("requirement", ""):
            with st.expander("最終優化 Prompt"):
                st.text(final_prompt[:500])
        
        with st.expander("原始 JSON 輸出"):
            st.json(result)
    
    elif status == "failure":
        st.markdown("### ❌ 執行失敗")
        st.error(f"錯誤: {result.get('error', '未知錯誤')}")


# ══════════════════════════════════════════
# 執行歷史
# ══════════════════════════════════════════
if st.session_state.history:
    st.divider()
    st.markdown("### 📜 執行歷史")
    for i, h in enumerate(reversed(st.session_state.history[-5:])):
        icon = "✅" if h["status"] == "success" else "⚠️" if h["status"] == "partial" else "❌"
        st.markdown(f"**{i+1}.** {icon} {h['requirement']}... ({h.get('elapsed', 0)}s)")
