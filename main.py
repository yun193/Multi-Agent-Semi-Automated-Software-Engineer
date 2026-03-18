"""
主程式入口 (Main Entry Point)
全自動軟體工程師系統 v2

使用方式：
    python main.py "你的需求描述"
    python main.py --demo     # 執行示範

使用者只需輸入需求，系統自動完成一切。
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
from config.settings import get_config

console = Console()


def print_banner():
    console.print(Panel(
        "[bold cyan]🤖 全自動軟體工程師 v2[/bold cyan]\n"
        "[dim]Architecture: Grok4.2 | 輸入需求，系統全自動完成[/dim]",
        border_style="cyan", padding=(0, 2)
    ))


def run(requirement: str):
    """執行統一流水線"""
    from workflows.unified_pipeline import UnifiedPipeline
    pipeline = UnifiedPipeline()
    return pipeline.run(requirement)


def main():
    print_banner()
    config = get_config()
    console.print(f"[dim]Architecture: {config.grok42.model_name}[/dim]\n")

    if len(sys.argv) > 1:
        args = sys.argv[1:]
        if args[0] in ("--help", "-h"):
            console.print("[bold]使用方式:[/bold]")
            console.print('  python main.py "你的需求"')
            console.print("  python main.py --demo")
            console.print("  python shell.py          # 互動式 Shell")
            console.print("  streamlit run ui_app.py  # Web UI")
            return
        elif args[0] == "--demo":
            run("Build a user authentication system with JWT Token and role-based access control")
        else:
            run(" ".join(args))
    else:
        console.print("[bold]請輸入需求（或使用 python shell.py 進入互動模式）：[/bold]")
        try:
            user_input = console.input("[bold cyan]需求> [/bold cyan]")
            if user_input.strip():
                run(user_input.strip())
        except (KeyboardInterrupt, EOFError):
            console.print("\n[dim]再見！[/dim]")


if __name__ == "__main__":
    main()
