from langgraph.graph import StateGraph, END
from models.state import TestState
from agents.planner import planner_agent
from agents.executer import executor_agent
from agents.supervisor import supervisor_agent

MAX_RETRIES = 1

def route_after_executor(state: TestState):
    if state.last_error:
        if state.retries >= MAX_RETRIES:
            state.execution_log.append("[Router] Max retries reached")
            return "supervisor"
        state.retries += 1
        state.execution_log.append("[Router] Replanning")
        return "planner"
    return "supervisor"


def route_next(state: TestState):
    """
    Determines the next node based on the Supervisor's state update.
    """
    if state.verdict == "PASS" or state.verdict == "FAIL":
        return END
    
    if len(state.plan) > 15: # safety limit
        state.verdict = "FAIL"
        state.failure_type = "MaxStepsReached"
        return END
        
    return "planner"


def build_graph():
    graph = StateGraph(TestState)

    graph.add_node("planner", planner_agent)
    graph.add_node("executor", executor_agent)
    graph.add_node("supervisor", supervisor_agent)

    graph.set_entry_point("planner")
    graph.add_edge("planner", "executor")
    graph.add_edge("executor", "supervisor")
    
    graph.add_conditional_edges(
        "supervisor",
        route_next,
        {
            "planner": "planner",
            END: END
        }
    )
    
    return graph.compile()

