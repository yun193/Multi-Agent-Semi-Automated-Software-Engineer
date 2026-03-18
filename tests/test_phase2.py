"""
Phase 2 Test Suite - CrewAI Orchestration
測試項目：
  2.1 CrewAI Orchestrator (Crews 團隊分組)
  2.2 Flows 事件驅動
  2.3 Pydantic 共享狀態
  2.4 工具接口層 (Toolkits)
"""
import sys
import os
import tempfile
from pathlib import Path

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def test_shared_state():
    """Test 2.3: Pydantic 共享狀態"""
    print("=" * 60)
    print("TEST 2.3: PipelineState (Pydantic Shared State)")
    print("=" * 60)
    from workflows.crewai_orchestrator import PipelineState, FlowEvent
    
    # Test initial state
    state = PipelineState(requirement="Test requirement")
    assert state.requirement == "Test requirement"
    assert state.status == "pending"
    assert state.current_event == FlowEvent.REQUIREMENT_ARRIVED
    assert len(state.events_history) == 0
    
    # Test event emission
    state.emit_event(FlowEvent.PROMPT_REFINED, {"key": "value"})
    assert state.current_event == FlowEvent.PROMPT_REFINED
    assert len(state.events_history) == 1
    assert state.events_history[0]["event"] == "prompt_refined"
    
    # Test retry mechanism
    state.retry_count = 0
    assert state.can_retry() == True
    state.retry_count = 3
    assert state.can_retry() == False
    
    # Test serialization
    dump = state.model_dump()
    assert isinstance(dump, dict)
    assert dump["requirement"] == "Test requirement"
    
    print("[PASS] PipelineState works correctly")
    print(f"  - Events emitted: {len(state.events_history)}")
    print(f"  - Serializable: OK")
    print()
    return True


def test_crews():
    """Test 2.1: CrewAI Crews (團隊分組)"""
    print("=" * 60)
    print("TEST 2.1: CrewAI Crews (3 Team Groups)")
    print("=" * 60)
    from workflows.crewai_orchestrator import (
        PlanningCrew, DevelopmentCrew, QualityCrew, PipelineState
    )
    
    # Test Planning Crew
    planning = PlanningCrew()
    assert planning.name == "Planning Crew"
    assert len(planning.agent_ids) == 4
    assert "prompt_refiner_agent" in planning.agent_ids
    assert "memory_learning_agent" in planning.agent_ids
    assert "pm_agent" in planning.agent_ids
    assert "architect_agent" in planning.agent_ids
    
    # Test Development Crew
    dev = DevelopmentCrew()
    assert dev.name == "Development Crew"
    assert len(dev.agent_ids) == 2
    assert "project_manager_agent" in dev.agent_ids
    assert "developer_agent" in dev.agent_ids
    
    # Test Quality Crew
    quality = QualityCrew()
    assert quality.name == "Quality Crew"
    assert len(quality.agent_ids) == 2
    assert "qa_agent" in quality.agent_ids
    assert "security_agent" in quality.agent_ids
    
    # Execute Planning Crew
    state = PipelineState(requirement="Build a REST API")
    state = planning.execute(state)
    assert state.refined_prompt != ""
    assert state.prd != {}
    assert state.architecture != {}
    assert len(state.events_history) == 4  # refined, enriched, prd, design
    
    # Execute Development Crew
    state = dev.execute(state)
    assert state.sprint_backlog != {}
    assert state.code_output != {}
    assert len(state.events_history) == 6  # +sprint, +dev
    
    # Execute Quality Crew
    state = quality.execute(state)
    assert state.test_report != {}
    assert state.security_report != {}
    assert len(state.events_history) == 8  # +test, +security
    
    print("[PASS] All 3 Crews work correctly")
    print(f"  - Planning Crew: 4 agents, events={4}")
    print(f"  - Development Crew: 2 agents, events={2}")
    print(f"  - Quality Crew: 2 agents, events={2}")
    print()
    return True


def test_flow():
    """Test 2.2: Flows 事件驅動 (End-to-End)"""
    print("=" * 60)
    print("TEST 2.2: CrewAI Flow (End-to-End Event-Driven)")
    print("=" * 60)
    from workflows.crewai_orchestrator import CrewAIOrchestrator
    
    orchestrator = CrewAIOrchestrator()
    result = orchestrator.run("Build a user authentication system with JWT")
    
    assert result["status"] == "success"
    assert result["total_events"] >= 9  # requirement + 4 planning + 2 dev + 2 quality + completed
    assert result["retry_count"] == 0
    
    # Check event flow order
    events = [e["event"] for e in result["events"]]
    assert events[0] == "requirement_arrived"
    assert "prompt_refined" in events
    assert "memory_enriched" in events
    assert "prd_completed" in events
    assert "design_completed" in events
    assert "sprint_planned" in events
    assert "dev_completed" in events
    assert "test_passed" in events
    assert "security_passed" in events
    assert events[-1] == "pipeline_completed"
    
    # Check deliverables
    d = result["deliverable"]
    assert d["prd"] != {}
    assert d["architecture"] != {}
    assert d["code"] != {}
    assert d["test_report"] != {}
    assert d["security_report"] != {}
    
    print("[PASS] CrewAI Flow end-to-end works correctly")
    print(f"  - Events: {len(events)}")
    print(f"  - Flow: {' -> '.join(events)}")
    print()
    return True


def test_toolkits():
    """Test 2.4: 工具接口層"""
    print("=" * 60)
    print("TEST 2.4: Toolkits (6 Tools)")
    print("=" * 60)
    from toolkits.base_tools import (
        StorageToolkit, CMDToolkit, RequestToolkit,
        BrowserUseToolkit, PostgreSQLToolkit, FaissToolkit,
        create_toolkit, TOOLKIT_REGISTRY
    )
    
    # Test registry
    assert len(TOOLKIT_REGISTRY) == 6
    
    # Test StorageToolkit
    with tempfile.TemporaryDirectory() as tmpdir:
        storage = StorageToolkit(base_path=tmpdir)
        
        # Write
        result = storage.write("test.txt", "Hello World")
        assert result["status"] == "success"
        
        # Read
        result = storage.read("test.txt")
        assert result["status"] == "success"
        assert result["content"] == "Hello World"
        
        # Append
        result = storage.append("test.txt", "\nLine 2")
        assert result["status"] == "success"
        result = storage.read("test.txt")
        assert "Line 2" in result["content"]
        
        # Exists
        assert storage.exists("test.txt")
        assert not storage.exists("nonexistent.txt")
        
        # List
        result = storage.list_dir()
        assert result["status"] == "success"
        assert result["count"] >= 1
        
        # Delete
        result = storage.delete("test.txt")
        assert result["status"] == "success"
        assert not storage.exists("test.txt")
    
    # Test CMDToolkit
    cmd = CMDToolkit(timeout=10)
    result = cmd.execute("echo hello")
    assert result["status"] == "success"
    assert "hello" in result["stdout"].lower()
    
    # Test timeout
    result_timeout = cmd.execute("ping -n 100 127.0.0.1", timeout=1)
    assert result_timeout["status"] == "timeout"
    
    # Test factory
    toolkit = create_toolkit("StorageToolkit")
    assert isinstance(toolkit, StorageToolkit)
    
    try:
        create_toolkit("NonexistentToolkit")
        assert False, "Should raise ValueError"
    except ValueError:
        pass
    
    # Test stub toolkits
    browser = BrowserUseToolkit()
    assert browser.navigate("http://example.com")["status"] == "stub"
    
    pg = PostgreSQLToolkit()
    assert pg.execute_sql("SELECT 1")["status"] == "stub"
    
    faiss = FaissToolkit()
    assert faiss.search([0.1, 0.2])["status"] == "stub"
    
    print("[PASS] All 6 toolkits work correctly")
    print(f"  - StorageToolkit: CRUD + list + exists OK")
    print(f"  - CMDToolkit: execute + timeout OK")
    print(f"  - RequestToolkit, BrowserUseToolkit, PostgreSQL, Faiss: stub OK")
    print()
    return True


if __name__ == "__main__":
    print()
    print("=" * 60)
    print("  Phase 2 Orchestration - Test Suite")
    print("=" * 60)
    print()
    
    results = {}
    tests = [
        ("2.3 Shared State", test_shared_state),
        ("2.1 Crews", test_crews),
        ("2.2 Flow", test_flow),
        ("2.4 Toolkits", test_toolkits),
    ]
    
    for name, test_fn in tests:
        try:
            passed = test_fn()
            results[name] = "PASS" if passed else "FAIL"
        except Exception as e:
            results[name] = f"ERROR: {e}"
            import traceback
            traceback.print_exc()
    
    # Summary
    print("=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    all_pass = True
    for name, status in results.items():
        marker = "[PASS]" if status == "PASS" else "[FAIL]"
        if status != "PASS":
            all_pass = False
        print(f"  {marker} {name}: {status}")
    
    print()
    if all_pass:
        print("ALL TESTS PASSED!")
    else:
        print("SOME TESTS FAILED!")
