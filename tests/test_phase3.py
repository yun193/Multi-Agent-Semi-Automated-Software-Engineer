"""
Phase 3 Test Suite - Self-Evolution (EvoAgentX)
測試項目：
  3.1 TextGrad 文字梯度引擎
  3.2 沙盒執行環境 (Python + Docker)
  3.3 EvoOptimizer 端到端演進迴圈
  3.4 長期記憶增強功能
"""
import sys
import os
import json
import tempfile
from pathlib import Path

os.environ.setdefault("PYTHONIOENCODING", "utf-8")
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)


def test_textgrad():
    """Test 3.1: TextGrad Engine"""
    print("=" * 60)
    print("TEST 3.1: TextGrad Engine")
    print("=" * 60)
    from workflows.evo_optimizer import TextGradEngine, PerformanceMetrics
    
    engine = TextGradEngine()
    
    # Test with weak metrics
    metrics = PerformanceMetrics(
        completeness=0.5,
        correctness=0.6,
        code_quality=0.4,
        security_score=0.3,
        test_coverage=0.2,
    )
    
    result = engine.compute_gradient("Build a REST API", metrics)
    assert result.original_prompt == "Build a REST API"
    assert len(result.optimized_prompt) > len(result.original_prompt)
    assert result.gradient_feedback != ""
    assert result.improvement_delta > 0
    
    # Test with good metrics (no optimization needed)
    good_metrics = PerformanceMetrics(
        completeness=0.9, correctness=0.95,
        code_quality=0.9, security_score=0.85,
        test_coverage=0.9
    )
    result_good = engine.compute_gradient("Build a REST API", good_metrics)
    assert result_good.improvement_delta == 0.0
    
    print("[PASS] TextGrad Engine works correctly")
    print(f"  - Weak metrics gradient: {result.gradient_feedback[:80]}...")
    print(f"  - Improvement delta: {result.improvement_delta:.2f}")
    print(f"  - Good metrics: no improvement needed")
    print()
    return True


def test_evaluator():
    """Test 3.1b: Pipeline Evaluator"""
    print("=" * 60)
    print("TEST 3.1b: Pipeline Evaluator")
    print("=" * 60)
    from workflows.evo_optimizer import PipelineEvaluator
    
    evaluator = PipelineEvaluator()
    
    # Test with complete result
    result = {
        "deliverable": {
            "prd": {"title": "Test PRD"},
            "architecture": {"pattern": "MVC"},
            "code": {"files_created": [{"path": "main.py"}, {"path": "utils.py"}]},
            "test_report": {"total_tests": 10, "passed": 9, "coverage": "85%"},
            "security_report": {"risk_level": "LOW"}
        }
    }
    
    metrics = evaluator.evaluate(result)
    assert metrics.completeness == 1.0  # all 5 deliverables
    assert metrics.correctness == 0.9   # 9/10 tests
    assert metrics.code_quality == 0.85  # 2 files
    assert metrics.security_score == 0.9  # LOW risk
    assert metrics.test_coverage == 0.85  # 85%
    assert 0.0 < metrics.overall_score <= 1.0
    
    # Test with empty result
    empty_metrics = evaluator.evaluate({"deliverable": {}})
    assert empty_metrics.completeness == 0.0
    
    print("[PASS] Pipeline Evaluator works correctly")
    print(f"  - Overall score: {metrics.overall_score:.3f}")
    print(f"  - Components: completeness={metrics.completeness}, correctness={metrics.correctness}")
    print()
    return True


def test_aflow():
    """Test 3.1c: AFlow Engine"""
    print("=" * 60)
    print("TEST 3.1c: AFlow Workflow Optimizer")
    print("=" * 60)
    from workflows.evo_optimizer import AFlowEngine, PerformanceMetrics
    
    aflow = AFlowEngine()
    
    # Not enough data
    suggestion = aflow.suggest_optimization()
    assert suggestion["confidence"] == 0.0
    
    # Record executions
    order1 = ["pm", "arch", "dev", "qa"]
    metrics1 = PerformanceMetrics(completeness=0.7, correctness=0.6,
                                  code_quality=0.5, security_score=0.4,
                                  test_coverage=0.3)
    aflow.record_execution(order1, metrics1)
    
    order2 = ["refiner", "pm", "arch", "dev", "qa"]
    metrics2 = PerformanceMetrics(completeness=0.9, correctness=0.85,
                                  code_quality=0.8, security_score=0.7,
                                  test_coverage=0.8)
    aflow.record_execution(order2, metrics2)
    
    suggestion = aflow.suggest_optimization()
    assert suggestion["confidence"] > 0
    assert suggestion["recommended_order"] == order2  # better scoring
    assert suggestion["total_executions"] == 2
    
    print("[PASS] AFlow Engine works correctly")
    print(f"  - Best score: {suggestion['best_score']:.3f}")
    print(f"  - Recommended order: {suggestion['recommended_order']}")
    print()
    return True


def test_sandbox():
    """Test 3.2: Sandbox Execution"""
    print("=" * 60)
    print("TEST 3.2: Sandbox (Python + Docker)")
    print("=" * 60)
    from core.sandbox.executor import PythonInterpreter, DockerInterpreter, SandboxManager
    
    # Test PythonInterpreter - success
    py = PythonInterpreter(timeout=10)
    result = py.execute("print('Hello from sandbox')")
    assert result.status == "success"
    assert "Hello from sandbox" in result.stdout
    assert result.sandbox_type == "python"
    assert result.execution_time_ms > 0
    
    # Test PythonInterpreter - security block
    result_blocked = py.execute("import subprocess; subprocess.run(['ls'])")
    assert result_blocked.status == "security_blocked"
    
    # Test PythonInterpreter - error
    result_err = py.execute("raise ValueError('test error')")
    assert result_err.status == "error"
    assert result_err.returncode != 0
    
    # Test PythonInterpreter - timeout
    result_timeout = py.execute("import time; time.sleep(100)", timeout=1)
    assert result_timeout.status == "timeout"
    
    # Test DockerInterpreter
    docker = DockerInterpreter()
    print(f"  Docker available: {docker.is_available}")
    
    # Test SandboxManager
    mgr = SandboxManager()
    backends = mgr.available_backends
    assert "python" in backends
    
    # Execute via manager (will use python since docker may not be available)
    result_mgr = mgr.execute("print(2 + 3)", prefer_docker=False)
    assert result_mgr.status == "success"
    assert "5" in result_mgr.stdout
    
    print("[PASS] Sandbox works correctly")
    print(f"  - Python: success, security_block, error, timeout OK")
    print(f"  - Docker available: {docker.is_available}")
    print(f"  - Backends: {backends}")
    print()
    return True


def test_evo_optimizer():
    """Test 3.3: EvoOptimizer End-to-End"""
    print("=" * 60)
    print("TEST 3.3: EvoOptimizer (Iterative Self-Evolution)")
    print("=" * 60)
    from workflows.evo_optimizer import EvoOptimizer
    
    optimizer = EvoOptimizer(max_iterations=2, target_score=0.95)
    result = optimizer.evolve("Build a user authentication system with JWT")
    
    assert result["status"] == "success"
    assert result["iterations"] >= 1
    assert result["best_score"] > 0
    assert len(result["evolution_history"]) >= 1
    assert "aflow_suggestion" in result
    assert result["best_result"] is not None
    
    # Check evolution history
    for record in result["evolution_history"]:
        assert "iteration" in record
        assert "overall_score" in record
        assert "prompt_hash" in record
    
    # Check score trend (should not decrease significantly)
    scores = [r["overall_score"] for r in result["evolution_history"]]
    print(f"  Score trend: {' -> '.join(f'{s:.3f}' for s in scores)}")
    
    print("[PASS] EvoOptimizer end-to-end works correctly")
    print(f"  - Iterations: {result['iterations']}")
    print(f"  - Best score: {result['best_score']:.3f}")
    print(f"  - Converged: {result['converged']}")
    print()
    return True


def test_enhanced_memory():
    """Test 3.4: Enhanced Long-Term Memory"""
    print("=" * 60)
    print("TEST 3.4: Enhanced Long-Term Memory")
    print("=" * 60)
    from core.memory.long_term import LongTermMemory
    
    with tempfile.TemporaryDirectory() as tmpdir:
        path = os.path.join(tmpdir, "test_memory.json")
        mem = LongTermMemory(storage_path=path)
        
        # Store entries
        mem.store("e1", "pm_agent", {"task": "build API", "result": "success"}, category="completed")
        mem.store("e2", "dev_agent", {"task": "implement auth", "result": "JWT"}, category="development")
        mem.store("e3", "qa_agent", {"task": "test coverage", "result": "85%"}, category="testing")
        
        # Keyword search
        results = mem.search_by_keyword("JWT")
        assert len(results) == 1
        assert results[0].id == "e2"
        
        results_api = mem.search_by_keyword("api")
        assert len(results_api) == 1
        
        # Get recent
        recent = mem.get_recent(2)
        assert len(recent) == 2
        
        # Access count
        mem.retrieve("e1")
        mem.retrieve("e1")
        most_accessed = mem.get_most_accessed(1)
        assert most_accessed[0].id == "e1"
        assert most_accessed[0].access_count == 2
        
        # Statistics
        stats = mem.get_statistics()
        assert stats["total"] == 3
        assert stats["categories"]["completed"] == 1
        assert stats["agents"]["pm_agent"] == 1
        assert stats["total_accesses"] == 2
        
        # Merge
        path2 = os.path.join(tmpdir, "other_memory.json")
        mem2 = LongTermMemory(storage_path=path2)
        mem2.store("e4", "security_agent", {"scan": "passed"}, category="security")
        
        merged = mem.merge(path2)
        assert merged == 1
        assert mem.size == 4
        
        # Merge duplicate (should not add)
        merged_again = mem.merge(path2)
        assert merged_again == 0
        
        # Merge nonexistent
        merged_none = mem.merge("/nonexistent/path.json")
        assert merged_none == 0
    
    print("[PASS] Enhanced Long-Term Memory works correctly")
    print(f"  - keyword search: OK")
    print(f"  - get_recent / get_most_accessed: OK")
    print(f"  - statistics: OK")
    print(f"  - merge: OK (with dedup)")
    print()
    return True


if __name__ == "__main__":
    print()
    print("=" * 60)
    print("  Phase 3 Self-Evolution - Test Suite")
    print("=" * 60)
    print()
    
    results = {}
    tests = [
        ("3.1a TextGrad", test_textgrad),
        ("3.1b Evaluator", test_evaluator),
        ("3.1c AFlow", test_aflow),
        ("3.2 Sandbox", test_sandbox),
        ("3.3 EvoOptimizer", test_evo_optimizer),
        ("3.4 Enhanced Memory", test_enhanced_memory),
    ]
    
    for name, test_fn in tests:
        try:
            passed = test_fn()
            results[name] = "PASS" if passed else "FAIL"
        except Exception as e:
            results[name] = f"ERROR: {e}"
            import traceback
            traceback.print_exc()
    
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
