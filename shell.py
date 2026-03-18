"""
互動式 Shell
全自動軟體工程師系統 v2

使用方式：
    python shell.py
"""
import sys
import os
from pathlib import Path

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.prompt import Prompt

console = Console()


def print_banner():
    console.print(Panel(
        "[bold cyan]🤖 全自動軟體工程師 v2[/bold cyan]\n"
        "[dim]輸入需求即可開始，系統自動完成所有階段[/dim]\n"
        "[dim]輸入 [bold]help[/bold] 查看說明[/dim]",
        border_style="cyan", padding=(0, 2)
    ))


def print_help():
    table = Table(title="📋 使用說明", border_style="cyan", show_lines=True)
    table.add_column("操作", style="bold cyan", width=28)
    table.add_column("說明", style="white")
    
    table.add_row(
        "直接輸入需求",
        "🚀 [bold]主要功能[/bold]\n"
        "輸入任何需求，系統自動執行完整流程：\n"
        "匿名化 → Prompt優化 → 記憶學習\n"
        "→ PM → 架構 → 專案管理 → 開發 → QA → 安全\n"
        "→ 自動除錯 → Giskard掃描 → 品質評估\n"
        "→ (不達標自動重跑) → 輸出結果"
    )
    table.add_row("demo", "執行內建示範需求")
    table.add_row("help", "顯示此說明")
    table.add_row("quit / exit", "退出")
    console.print(table)
    
    console.print()
    console.print("[dim]━━━ 進階工具（可單獨使用）━━━[/dim]")
    
    tool_table = Table(border_style="yellow")
    tool_table.add_column("指令", style="bold yellow", width=22)
    tool_table.add_column("說明", style="white")
    tool_table.add_row("debug <錯誤訊息>", "SWE-agent 自動除錯")
    tool_table.add_row("scan <文字>", "Giskard 安全掃描")
    tool_table.add_row("mask <文字>", "匿名化遮罩")
    tool_table.add_row("unmask <文字>", "還原遮罩")
    tool_table.add_row("status", "系統狀態")
    tool_table.add_row("memory", "記憶統計")
    console.print(tool_table)


def cmd_run(requirement: str):
    from workflows.unified_pipeline import UnifiedPipeline
    pipeline = UnifiedPipeline()
    pipeline.run(requirement)


def cmd_debug(args: str):
    if not args.strip():
        console.print("[yellow]用法: debug <錯誤訊息>[/yellow]")
        return
    from workflows.swe_debugger import SWEDebugger
    dbg = SWEDebugger()
    result = dbg.auto_fix(args.strip())
    table = Table(title="🐛 除錯結果", border_style="yellow")
    table.add_column("欄位", style="yellow")
    table.add_column("值", style="white")
    table.add_row("狀態", result.status)
    table.add_row("診斷", result.diagnosis)
    table.add_row("修復數", str(len(result.patches)))
    for i, p in enumerate(result.patches):
        table.add_row(f"  修復 {i+1}", f"{p.fix_description} ({p.confidence:.0%})")
    console.print(table)


def cmd_scan(args: str):
    if not args.strip():
        console.print("[yellow]用法: scan <文字>[/yellow]")
        return
    from core.security.giskard_scanner import GiskardScanner
    scanner = GiskardScanner()
    report = scanner.scan_all(args.strip())
    type_names = {"hallucination": "幻覺", "injection": "注入", "data_leakage": "洩漏", "bias": "偏見"}
    for sr in report.scan_results:
        icon = "✅" if sr.passed else "❌"
        console.print(f"  {icon} {type_names.get(sr.scan_type, sr.scan_type)}: {sr.severity}")
    console.print(f"  綜合: {report.overall_status} | 風險: {report.risk_level}")


def cmd_mask(args: str):
    if not args.strip():
        console.print("[yellow]用法: mask <文字>[/yellow]")
        return
    from core.security.anonymizer import Anonymizer
    anon = Anonymizer()
    console.print(Panel(anon.mask(args.strip()), title="🔒 遮罩結果", border_style="blue"))


def cmd_unmask(args: str):
    console.print("[dim]還原需同一 Session, 請用統一流水線自動處理[/dim]")


def cmd_status():
    table = Table(title="📊 系統狀態", border_style="cyan")
    table.add_column("模組", style="cyan")
    table.add_column("說明", style="white")
    table.add_row("統一流水線", "匿名化→前處理→MetaGPT→CrewAI→除錯→掃描→品質評估→還原")
    table.add_row("沙盒", "PythonInterpreter + DockerInterpreter")
    table.add_row("長期記憶", "JSON 持久化 + keyword search + merge")
    console.print(table)


def cmd_memory():
    from core.memory.long_term import LongTermMemory
    mem = LongTermMemory()
    stats = mem.get_statistics()
    table = Table(title="🧠 記憶統計", border_style="magenta")
    table.add_column("指標", style="magenta")
    table.add_column("值", style="white")
    table.add_row("記憶條目", str(stats.get("total", 0)))
    table.add_row("總存取數", str(stats.get("total_accesses", 0)))
    console.print(table)


TOOL_COMMANDS = {
    "debug": cmd_debug,
    "scan": cmd_scan,
    "mask": cmd_mask,
    "unmask": cmd_unmask,
    "status": lambda _: cmd_status(),
    "memory": lambda _: cmd_memory(),
    "help": lambda _: print_help(),
}


def main():
    print_banner()
    
    while True:
        try:
            user_input = Prompt.ask("\n[bold cyan]agent-v2[/bold cyan]")
            
            if not user_input.strip():
                continue
            
            if user_input.strip().lower() in ("quit", "exit", "q"):
                console.print("[dim]再見！[/dim]")
                break
            
            if user_input.strip().lower() == "demo":
                cmd_run("Build a user authentication system with JWT Token and role-based access control")
                continue
            
            parts = user_input.strip().split(maxsplit=1)
            cmd = parts[0].lower()
            args = parts[1] if len(parts) > 1 else ""
            
            handler = TOOL_COMMANDS.get(cmd)
            if handler:
                handler(args)
            else:
                # 任何其他輸入 → 直接執行統一流水線
                cmd_run(user_input.strip())
                
        except KeyboardInterrupt:
            console.print("\n[dim]再見！[/dim]")
            break
        except Exception as e:
            console.print(f"[bold red]錯誤: {e}[/bold red]")


if __name__ == "__main__":
    main()
