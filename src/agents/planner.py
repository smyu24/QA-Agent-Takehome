import os
import base64
import subprocess
from typing import Optional
from models.state import TestState
from llm.manager import LLMManager
from tools.adb import get_screen_size,get_tappable_elements

_llm_manager: Optional[LLMManager] = None

# Get screen dimensions
# width, height = None, None
# if not width or not height:
#     try:
#         width, height = get_screen_size()
#         screen_info = f"\nScreen Size: {width}x{height} pixels"
#     except:
#         screen_info = "\nScreen Size: Unknown (assume 1080x2400)"
    
    
PLANNER_SYSTEM_PROMPT = """
You are a QA Automation Agent. Your goal is to complete test cases by planning one next action step at a time.

Goal: {test_description}

Given the available UI Elements, select the next choice:
{screen_content}

Previous Moves:
{Previous}

## Available Tools

You have access to these functions to control the Android device:

def tap_element(text: str):
    '''ONLY USE TO TAP Button, Field, or other Interactives; CANNOT USE ON TEXT ELEMENTS. PREFERRED TAP METHOD. The system will automatically find the element and tap it.'''

def tap(x: int, y: int):
    '''Tap at exact coordinates. Use when element has no text or tap_element fails.'''
    
def type_text(text: str, x: int, y: int):
    '''Type text into focused input field. PREFERRED TYPE METHOD. Input coordinate location of field you want to type in. If text you want is already input there, need to press the Submit button or a different button for progression'''
    
def clear_text_field(num_of_chars: int = 10):
    '''Use this to remove unwanted text'''
    
def press_enter():
    '''Press Enter/Return key.'''
    
def press_back():
    '''Press Back button.'''
    
def scroll_down():
    '''Scroll down the screen.'''
    
def scroll_up():
    '''Scroll up the screen.'''
    
def launch_app(package_name: str):
    '''Launch an app by package name.'''

def close_app(package_name: str):
    '''Force stop an app. If current app is not correct app to be in'''
    
def clear_app_data(package_name: str):
    '''Clear all data for an app.'''

OUTPUT EXACTLY ONE FUNCTION CALL AND NOTHING ELSE.

## Valid Output Examples

_ is placeholder for some value.

tap_element(_)
type_text("_")
scroll_down()
launch_app("_")
press_enter()

YOUR ENTIRE RESPONSE MUST BE EXACTLY ONE FUNCTION CALL WITH NO ADDITIONAL TEXT.
"""

def set_llm_manager(manager: LLMManager):
    global _llm_manager
    _llm_manager = manager

from tools.adb import screenshot
def get_latest_screenshot_b64(output_path: str = "temp_screenshot.png") -> str:
    """Captures a fresh screenshot and returns base64 string."""
    try:
        screenshot(output_path)
        with open(output_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        print(f"[Executor] Error taking screenshot: {e}")
        return ""


def planner_agent(state: TestState) -> TestState:
    """
    Reactive Planner:
    1. Looks at the current screen + Test Description + History.
    2. Decides the IMMEDIATE next step.
    """
    print("--- PLANNER AGENT ---")
    
    if not _llm_manager:
        raise ValueError("LLM Manager not initialized")
    
    if state.verdict == "PASS":
        state.execution_log.append("[Planner] Test already completed.")
        return state

    # get fresh screenshot
    temp_screenshot_path = os.path.join(os.getcwd(), "temp_screenshot.png")
    screenshot_b64 = get_latest_screenshot_b64(temp_screenshot_path) 
    state.screenshot_path = temp_screenshot_path
    state.screenshot_history.append(temp_screenshot_path)
    
    if not screenshot_b64: 
        state.execution_log.append("[Planner] Failed: No screenshot available")
        return state
    import time
    time.sleep(0.2)
    tappable_info = get_tappable_elements(temp_screenshot_path)
    state.execution_log.append(f"[Planner] Tappable Elements Info:\n{tappable_info}")

    # insert tappable info into system prompt
    prompt_with_elements = PLANNER_SYSTEM_PROMPT.format(
        screen_content=f"{tappable_info}", test_description=f"{state.test_description}", Previous=state.execution_log[:-3]
    )

    try:
        # non-streaming LLM
        response = _llm_manager.generate(
            prompt=prompt_with_elements,
            role="planner",
            max_tokens=300
        )
        print(tappable_info)

        # non-streaming: response is a dict with 'text'
        function_call = response.get("text", "").strip()

        # Clean markdown / python code if any
        if function_call.startswith("```"):
            lines = function_call.split("\n")
            function_call = "\n".join(lines[1:-1]).strip()
        if function_call.lower().startswith("python"):
            function_call = function_call[6:].strip()

        # take only the first line
        function_call = function_call.split("\n")[0].strip()

        # add to plan
        state.plan.append(function_call)
        state.execution_log.append(f"[Planner] Planned: {function_call}")
        print(f"[Planner] Next action: {function_call}")

    except Exception as e:
        state.last_error = f"Planner error: {str(e)}"
        state.execution_log.append(f"[Planner] Failed: {str(e)}")
        print(f"[Planner] Error: {e}")

    return state




        # VISION VERSION:
    #     # Call LLM with vision
    #     response = _llm_manager.generate_with_vision(
    #         prompt=prompt_with_elements,
    #         images=[screenshot_b64],
    #         role="planner",
    #         max_tokens=150
    #     )
    #     print(prompt_with_elements)
        
    #     # Extract the function call from response
    #     function_call = response["text"].strip()
        
    #     # Clean up response - remove markdown code blocks
    #     if function_call.startswith("```"):
    #         lines = function_call.split("\n")
    #         function_call = "\n".join(lines[1:-1]).strip()
        
    #     # Remove "python" language identifier
    #     if function_call.lower().startswith("python"):
    #         function_call = function_call[6:].strip()
        
    #     # Take only the first line if multiple lines
    #     function_call = function_call.split("\n")[0].strip()
        
    #     # Add to plan
    #     state.plan.append(function_call)
    #     state.execution_log.append(f"[Planner] Planned: {function_call}")
        
    #     print(f"[Planner] Next action: {function_call}")
        
    # except Exception as e:
    #     state.last_error = f"Planner error: {str(e)}"
    #     state.execution_log.append(f"[Planner] Failed: {str(e)}")
    #     print(f"[Planner] Error: {e}")

    # return state