from graph.workflow import build_graph
from models.state import TestState
from llm.manager import LLMManager
from config.llm_config import LLMConfig, get_preset_config
import agents.planner as planner
import agents.executer as executor
import agents.supervisor as supervisor
import argparse
import os

def setup_llm(config_name: str = "balanced") -> LLMManager:
    """Initialize LLM manager with LangGraph configuration
    
    Args:
        config_name: Preset name, 'env', or path to JSON file
    
    Returns:
        Initialized LLMManager
    """
    
    # Load config (from preset, file, or env)
    if config_name.endswith('.json'):
        config = LLMConfig.from_file(config_name)
        print(f"📄 Loaded config from: {config_name}")
    elif config_name == "env":
        config = LLMConfig.from_env()
        print("🌍 Loaded config from environment variables")
    else:
        config = get_preset_config(config_name)
        print(f"⚙️  Using preset config: {config_name}")
    
    print(f"🤖 Provider: {config.provider}")
    print(f"📦 Model: {config.model}")
    
    manager = LLMManager(config)
    
    # set manager in all agents
    planner.set_llm_manager(manager)
    executor.set_llm_manager(manager)
    supervisor.set_llm_manager(manager)
    
    return manager


def run_test(name: str, description: str, llm_manager: LLMManager) -> TestState:
    state = TestState(
        test_name=name,
        test_description=description,
    )

    state.add_log(f"Starting test: {name}", "INFO")

    graph = build_graph()

    try:
        final = graph.invoke(
            state,
            config={"recursion_limit": 100},
            on_stream=lambda chunk: state.add_log(chunk, "THOUGHT")
        )

        if hasattr(final, 'complete'):
            final.complete()
        
        if hasattr(final, 'to_report'):
            print(final.to_report())
        else:
            print("=" * 50)
            print(f"{state.test_name}: {state.verdict}")
            for log in state.execution_log:
                print(f"  {log}")
            print("=" * 50)
        
        if isinstance(final, TestState):
            return final
        elif isinstance(final, dict):
            return TestState(**final)
        else:
            return state


    except Exception as e:
        error_msg = f"Critical failure: {e}"
        state.add_log(error_msg, "ERROR")
        state.verdict = "FAIL"
        state.failure_type = "SystemFailure"

        if hasattr(state, 'complete'):
            state.complete()
        if hasattr(state, 'to_report'):
            print(state.to_report())
        else:
            print("=" * 50)
            print(f"{state.test_name}: {state.verdict}")
            print(f"Error: {error_msg}")
            for log in state.execution_log:
                print(f"  {log}")
            print("=" * 50)
        
        return state

def run_test_suite(tests, llm_manager: LLMManager):
    """Run multiple tests and show usage statistics
    
    Args:
        tests: List of (name, description) tuples
        llm_manager: Initialized LLM manager
    
    Returns:
        List of test results
    """
    results = []
    
    for name, description in tests:
        result = run_test(name, description, llm_manager)
        results.append(result)
    
    # Test summary
    print("\n" + "="*60)
    print("TEST SUITE SUMMARY")
    print("="*60)
    
    passed = sum(
        1 for r in results
        if hasattr(r, "verdict") and r.verdict == "PASS"
    )

    failed = sum(
        1 for r in results
        if hasattr(r, "verdict") and r.verdict == "FAIL"
    )

    
    print(f"Total: {len(results)}")
    print(f"Passed: {passed} ({passed/len(results)*100:.1f}%)")
    print(f"Failed: {failed} ({failed/len(results)*100:.1f}%)")
    
    # LLM usage summary
    print("\n" + "="*60)
    print("LLM USAGE SUMMARY")
    print("="*60)
    
    usage = llm_manager.get_usage_summary()
    
    print(f"\nProvider: {usage['config']['provider']}")
    print(f"Model: {usage['config']['model']}")
    
    print("\nBy Role:")
    for role, stats in usage['by_role'].items():
        if stats['calls'] > 0:
            print(f"  {role.capitalize()}:")
            print(f"    Calls: {stats['calls']}")
            print(f"    Input tokens: {stats['input_tokens']:,}")
            print(f"    Output tokens: {stats['output_tokens']:,}")
    
    print(f"\nTotal:")
    print(f"  Calls: {usage['total']['calls']}")
    print(f"  Total tokens: {usage['total']['total_tokens']:,}")
    print("="*60)
    
    return results

def main():
    parser = argparse.ArgumentParser(
        description="Mobile QA Test Runner with LangGraph"
    )
    parser.add_argument(
        "--config",
        default="balanced",
        help="Config preset name, 'env', or path to JSON file (default: balanced)"
    )
    parser.add_argument(
        "--list-presets",
        action="store_true",
        help="List available config presets"
    )
    
    args = parser.parse_args()
    
    if args.list_presets:
        from config.llm_config import PRESET_CONFIGS
        print("\nAvailable config presets:")
        for name, config in PRESET_CONFIGS.items():
            print(f"  {name:15} - {config.provider}/{config.model}")
        print("\nUsage examples:")
        print("  python main.py --config balanced")
        print("  python main.py --config openai")
        print("  python main.py --config env")
        print("  python main.py --config my_config.json")
        return
    
    if args.config != "local":
        config_test = (
            LLMConfig.from_file(args.config) if args.config.endswith('.json')
            else LLMConfig.from_env() if args.config == "env"
            else get_preset_config(args.config)
        )
        
        if config_test.provider != "ollama":
            env_var = config_test.get_api_key_env_var()
            if env_var and not os.environ.get(env_var):
                print(f"❌ ERROR: {env_var} not set")
                print(f"\nSet it with: export {env_var}='your-key'")
                print("\nOr use local models: python main.py --config local")
                return
    
    try:
        llm_manager = setup_llm(args.config)
    except Exception as e:
        print(f"❌ Failed to initialize LLM: {e}")
        return
    
    # Define tests
    tests = [
        ("Open Obsidian, create a new Vault named 'InternVault', and enter the vault.",  "Open Obsidian, create a new Vault named 'InternVault', and enter the vault."),
        ("Create a new note titled 'Meeting Notes' and type the text 'Daily Standup' into the body.", "Create a new note titled 'Meeting Notes' and type the text 'Daily Standup' into the body."),
        ("Within the Obsidian app, Go to Settings and verify that the 'Appearance' tab icon is the color Red.", "Within the Obsidian app, Go to Settings and verify that the 'Appearance' tab icon is the color Red."),
        ("Find and click the 'Print to PDF' button in the main file menu." , "Find and click the 'Print to PDF' button in the main file menu." ),
    ]

    results = run_test_suite(tests, llm_manager)
    
    import json
    output_file = "test_results.json"
    
    results_dict = []
    for r in results:
        if hasattr(r, 'model_dump'):
            results_dict.append(r.model_dump())
        elif hasattr(r, 'dict'):
            results_dict.append(r.dict())
        else:
            results_dict.append({
                "test_name": r.test_name,
                "verdict": r.verdict,
                "execution_log": r.execution_log,
            })
    
    with open(output_file, "w") as f:
        json.dump(results_dict, f, indent=2, default=str)
    
    print(f"\n✅ Results saved to {output_file}")

if __name__ == "__main__":
    main()