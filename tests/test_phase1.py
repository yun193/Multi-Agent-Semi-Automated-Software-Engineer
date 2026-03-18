"""
第一階段 Foundation 測試
驗證所有核心模組正常運作
"""
import sys
import os
from pathlib import Path

# Fix Windows encoding
os.environ["PYTHONIOENCODING"] = "utf-8"
if sys.platform == "win32":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

# Add project root to path
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import json

def test_config():
    """Test 1.1: Config module"""
    print("=" * 60)
    print("TEST 1.1: Config Module")
    print("=" * 60)
    from config.settings import get_config, reset_config
    
    config = get_config()
    assert config.project_name == "Fully Automated Software Engineer v2"
    assert config.grok42.model_name == "grok-4.2"
    assert config.grok42.temperature == 0.7
    assert config.security.enable_anonymization == True
    assert config.security.hitl_enabled == True
    
    # Test reset
    new_config = reset_config(debug_mode=False)
    assert new_config.debug_mode == False
    reset_config()  # restore default
    
    print("[PASS] Config module works correctly")
    print(f"  - Project: {config.project_name}")
    print(f"  - Grok4.2 model: {config.grok42.model_name}")
    print(f"  - HITL enabled: {config.security.hitl_enabled}")
    print()
    return True


def test_dag_router():
    """Test 1.2: DAG Router"""
    print("=" * 60)
    print("TEST 1.2: DAG Router")
    print("=" * 60)
    from core.dag_router import DAGRouter
    
    router = DAGRouter()
    
    # Test pipeline loading
    pipeline = router.pipeline
    assert len(pipeline) == 8, f"Expected 8 agents, got {len(pipeline)}"
    assert pipeline[0] == "prompt_refiner_agent"
    assert pipeline[1] == "memory_learning_agent"
    assert pipeline[2] == "pm_agent"
    assert pipeline[-1] == "security_agent"
    
    # Test sequential advancement
    router.reset()
    first = router.get_next_agent()
    assert first == "prompt_refiner_agent"
    
    next_agent = router.advance("prompt_refiner_agent", {"status": "success"})
    assert next_agent == "memory_learning_agent"
    
    next_agent = router.advance("memory_learning_agent", {"status": "success"})
    assert next_agent == "pm_agent"
    
    # Test feedback loop
    router.reset()
    router.get_next_agent()
    router.advance("pm_agent", {"status": "success"})
    next_agent = router.advance("architect_agent", {"status": "failure", "type": "test_failure"})
    # Should route back based on feedback_loops config
    assert next_agent is not None
    
    print("[PASS] DAG Router works correctly")
    print(f"  - Pipeline: {' -> '.join(pipeline)}")
    print(f"  - Feedback loops functional")
    print()
    return True


def test_memory():
    """Test 1.3: Memory Module"""
    print("=" * 60)
    print("TEST 1.3: Memory Module")
    print("=" * 60)
    from core.memory.short_term import ShortTermMemory
    from core.memory.long_term import LongTermMemory
    
    # Short-term memory
    stm = ShortTermMemory(max_entries=5)
    stm.store("pm_agent", "PRD document", role="PM")
    stm.store("architect_agent", "Architecture doc", role="Architect")
    stm.store("developer_agent", "Code output", role="Developer")
    
    assert stm.size == 3
    assert len(stm.get_by_agent("pm_agent")) == 1
    assert len(stm.get_recent(2)) == 2
    
    context = stm.get_context_string(2)
    assert "Developer" in context or "Code output" in context
    
    # Test overflow
    for i in range(10):
        stm.store(f"agent_{i}", f"data_{i}")
    assert stm.size == 5  # max_entries = 5
    
    stm.clear()
    assert stm.size == 0
    
    # Long-term memory (use temp path)
    import tempfile
    temp_path = os.path.join(tempfile.gettempdir(), "test_ltm.json")
    ltm = LongTermMemory(storage_path=temp_path)
    ltm.clear()
    
    ltm.store("entry1", "pm_agent", "Test content", category="test")
    assert ltm.size == 1
    
    entry = ltm.retrieve("entry1")
    assert entry is not None
    assert entry.content == "Test content"
    assert entry.access_count == 1
    
    results = ltm.search_by_category("test")
    assert len(results) == 1
    
    ltm.delete("entry1")
    assert ltm.size == 0
    
    # Cleanup
    if os.path.exists(temp_path):
        os.remove(temp_path)
    
    print("[PASS] Memory module works correctly")
    print(f"  - ShortTermMemory: deque with overflow protection")
    print(f"  - LongTermMemory: JSON persistence with search")
    print()
    return True


def test_agents():
    """Test 1.4-1.5: Agent Base Class & Role Agents"""
    print("=" * 60)
    print("TEST 1.4-1.5: Agents (8 agents including PromptRefiner + MemoryLearning)")
    print("=" * 60)
    from agents.base_agent import BaseAgent
    from agents.role_agents import create_agent, AGENT_REGISTRY
    
    # Test factory - now 8 agents
    assert len(AGENT_REGISTRY) == 8, f"Expected 8 agents, got {len(AGENT_REGISTRY)}"
    
    # Test each agent exists
    for agent_id in AGENT_REGISTRY:
        agent = create_agent(agent_id)
        assert agent.agent_id == agent_id
        assert agent.name != ""
        assert len(agent.responsibilities) > 0
    
    # Test PromptRefiner Agent
    refiner = create_agent("prompt_refiner_agent")
    result = refiner.run({"requirement": "Build a JWT authentication system"})
    assert result["status"] == "success"
    data = result["data"]["output"]
    assert "refined_prompt" in data
    assert "semantic_analysis" in data
    assert data["semantic_analysis"]["intent"] == "build"
    assert "JWT" in data["semantic_analysis"]["entities"]
    print(f"  PromptRefiner: intent={data['semantic_analysis']['intent']}, entities={data['semantic_analysis']['entities']}")
    
    # Test MemoryLearning Agent
    mem_agent = create_agent("memory_learning_agent")
    mem_result = mem_agent.run({"data": {"output": data}})
    assert mem_result["status"] == "success"
    enriched = mem_result["data"]["output"]
    assert "enriched_prompt" in str(enriched) or "refined_prompt" in enriched
    assert "learning_notes" in enriched
    print(f"  MemoryLearning: notes={enriched['learning_notes']}")
    
    # Test PM Agent failure (empty requirement)
    pm = create_agent("pm_agent")
    result_fail = pm.run({"requirement": ""})
    assert result_fail["status"] == "failure"
    
    # Test invalid agent
    try:
        create_agent("nonexistent_agent")
        assert False, "Should have raised ValueError"
    except ValueError:
        pass
    
    print("[PASS] All 8 agents work correctly")
    print(f"  - Agents: {list(AGENT_REGISTRY.keys())}")
    print()
    return True


def test_pipeline():
    """Test 1.6-1.7: MetaGPT Pipeline (with PromptRefiner + MemoryLearning)"""
    print("=" * 60)
    print("TEST 1.6-1.7: MetaGPT Pipeline (End-to-End, 8 Agents)")
    print("=" * 60)
    from workflows.metagpt_pipeline import MetaGPTPipeline
    
    pipeline = MetaGPTPipeline()
    result = pipeline.run("Build a user authentication system with JWT")
    
    assert result["status"] == "success"
    assert result["steps_completed"] == 8, f"Expected 8 steps, got {result['steps_completed']}"
    assert result["memory_entries"] == 8
    assert "deliverable" in result
    assert "execution_log" in result
    
    # Verify execution log
    log = result["execution_log"]
    assert len(log) == 8
    for entry in log:
        assert entry["status"] == "success"
    
    # Verify new agents ran first
    assert log[0]["agent"] == "prompt_refiner_agent"
    assert log[1]["agent"] == "memory_learning_agent"
    assert log[2]["agent"] == "pm_agent"
    
    print("[PASS] MetaGPT Pipeline end-to-end works correctly")
    print(f"  - Steps completed: {result['steps_completed']}")
    print(f"  - Memory entries: {result['memory_entries']}")
    print(f"  - Pipeline order: {' -> '.join(e['agent'] for e in log)}")
    print()
    return True


def main():
    """Run all tests"""
    print()
    print("*" * 60)
    print("  Phase 1 Foundation - Test Suite")
    print("  Fully Automated Software Engineer v2")
    print("*" * 60)
    print()
    
    tests = [
        ("1.1 Config", test_config),
        ("1.2 DAG Router", test_dag_router),
        ("1.3 Memory", test_memory),
        ("1.4-1.5 Agents", test_agents),
        ("1.6-1.7 Pipeline", test_pipeline),
    ]
    
    results = []
    for name, test_fn in tests:
        try:
            passed = test_fn()
            results.append((name, "PASS" if passed else "FAIL"))
        except Exception as e:
            results.append((name, f"ERROR: {e}"))
            import traceback
            traceback.print_exc()
            print()
    
    # Summary
    print("=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    all_pass = True
    for name, status in results:
        icon = "[PASS]" if status == "PASS" else "[FAIL]"
        print(f"  {icon} {name}: {status}")
        if status != "PASS":
            all_pass = False
    
    print()
    if all_pass:
        print("ALL TESTS PASSED!")
    else:
        print("SOME TESTS FAILED!")
        sys.exit(1)


if __name__ == "__main__":
    main()
