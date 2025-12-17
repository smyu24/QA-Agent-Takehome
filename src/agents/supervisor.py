import base64
from typing import Optional, Literal
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from models.state import TestState
from llm.manager import LLMManager

_llm_manager: Optional[LLMManager] = None

def set_llm_manager(manager: LLMManager):
    global _llm_manager
    _llm_manager = manager

class SupervisorVerdict(BaseModel):
    status: Literal["PASS", "FAIL", "CONTINUE"]
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)


def get_latest_screenshot_b64(state: TestState) -> Optional[str]:
    """
    Safely load latest screenshot from state and return base64 string.
    Returns None if no screenshot exists.
    """
    if not state.screenshot_path:
        return None

    try:
        with open(state.screenshot_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        state.execution_log.append(f"[Supervisor] Failed to load screenshot: {e}")
        return None


def supervisor_agent(state: TestState) -> TestState:
    """
    Supervisor:
    - Reviews test description + recent execution
    - Optionally reviews screenshot
    - Decides PASS / FAIL / CONTINUE

    IMPORTANT:
    - state.verdict is ONLY: PASS | FAIL | None
    - CONTINUE is a control signal, not a verdict
    """

    print("--- SUPERVISOR AGENT ---")

    if state.plan_attempts >= state.max_retries:
        state.execution_log.append(
            "[Supervisor] Max plan attempts reached. Failing test."
        )
        state.verdict = "FAIL"
        state.failure_type = "MaxRetriesExceeded"
        state.confidence_score = 0.0
        return state

    if not _llm_manager:
        state.execution_log.append("[Supervisor] No LLM manager available.")
        state.verdict = "FAIL"
        state.failure_type = "SystemFailure"
        state.confidence_score = 0.0
        return state

    screenshot_b64 = get_latest_screenshot_b64(state)

    system_prompt = """
You are a QA Supervisor for UI tests. Your job is to determine if test objectives are met by carefully analyzing visual evidence.

## Evaluation Rules

**PASS** - ALL of these must be true:
- The test objective is COMPLETELY fulfilled
- Visual evidence in the screenshot confirms completion
- All required steps have been executed successfully
- The end state matches the expected outcome
- No errors or warnings are visible

**FAIL** - ANY of these is true:
- An error dialog or crash is visible
- The test objective is impossible to complete (e.g., missing permissions, broken UI)
- The same action has been attempted 3+ times without progress
- The test has clearly gone off track (wrong app, wrong screen)
- A critical step failed and cannot be recovered

**CONTINUE** - Default when:
- The test is making progress but not yet complete
- The objective requires more steps
- The current screen shows intermediate state
- Uncertainty exists - when in doubt, choose CONTINUE

## Critical Guidelines

1. **Evidence Required**: The screenshot must show the final desired state, not just progress toward it
2. **Distinguish Progress from Completion**
3. **Check Execution History**: Look for patterns of repeated failures or getting stuck
4. **Default to CONTINUE**: If uncertain, always choose CONTINUE over PASS

## Common False Positive Scenarios to Avoid

- Marking PASS when an app just launched (unless the objective was "launch app")
- Marking PASS when a button was tapped (unless the objective was "tap button")
- Marking PASS when on an intermediate screen before the final state
- Marking PASS based on action taken rather than outcome achieved

## Output Format

Respond with ONLY valid JSON (no markdown, no extra text):

{
    "status": "PASS" | "FAIL" | "CONTINUE",
    "reasoning": "Detailed explanation referencing specific visual evidence from the screenshot and execution history",
    "confidence": 0.95
}

**Confidence Scoring**:
- 0.95-1.0: Absolute certainty with clear visual proof
- 0.80-0.94: High confidence, strong evidence
- 0.60-0.79: Moderate confidence, some ambiguity
- 0.40-0.59: Low confidence, unclear state
- 0.0-0.39: Very uncertain, should be CONTINUE

**Remember**: 
- PASS requires proof that the FINAL GOAL is achieved, not just progress
- When in doubt, choose CONTINUE
- Better to run extra steps than incorrectly mark as PASS
""".strip()

    user_content = [
        {
            "type": "text",
            "text": f"""
Test Case:
{state.test_description}
""".strip()
        }
    ]

    if screenshot_b64:
        user_content.append(
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/png;base64,{screenshot_b64}"
                }
            }
        )
    try:
        model = (
            _llm_manager.models.get("supervisor")
            or _llm_manager.models.get("default")
        )

        structured_llm = model.with_structured_output(SupervisorVerdict)

        verdict: SupervisorVerdict = structured_llm.invoke(
            [
                SystemMessage(content=system_prompt),
                HumanMessage(content=user_content),
            ]
        )

        state.execution_log.append(
            f"[Supervisor] Verdict: {verdict.status} - {verdict.reasoning}"
        )

        if verdict.status == "PASS":
            state.verdict = "PASS"

        elif verdict.status == "FAIL":
            state.verdict = "FAIL"
            state.failure_type = "AssertionFailure"

        else:
            # CONTINUE → do NOT set verdict
            state.verdict = None

        state.confidence_score = verdict.confidence

    except Exception as e:
        state.execution_log.append(f"[Supervisor] Error: {e}")
        state.verdict = "FAIL"
        state.failure_type = "SupervisorFailure"
        state.confidence_score = 0.0

    return state