import os
import time
import base64
import re
from typing import Optional
from models.state import TestState
from llm.manager import LLMManager
from tools.adb import (
    tap, type_text, press_enter, press_back, press_key, screenshot, swipe,
    scroll_down, scroll_up, launch_app, close_app, clear_app_data, get_screen_size, tap_element
)

_llm_manager: Optional[LLMManager] = None

def set_llm_manager(manager: LLMManager):
    global _llm_manager
    _llm_manager = manager

def get_latest_screenshot_b64(output_path: str = "temp_screenshot.png") -> str:
    """Captures a fresh screenshot and returns base64 string."""
    try:
        screenshot(output_path)
        with open(output_path, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")
    except Exception as e:
        print(f"[Executor] Error taking screenshot: {e}")
        return ""

def parse_function_call(function_call: str) -> tuple[str, list, dict]:
    """
    Parse a function call string like 'tap(540, 1200)' or 'type_text("hello")'.
    Returns (function_name, args, kwargs)
    """
    function_call = function_call.strip()
    
    # Match function_name(arguments)
    match = re.match(r'(\w+)\((.*)\)', function_call, re.DOTALL)
    if not match:
        raise ValueError(f"Invalid function call format: {function_call}")
    
    func_name = match.group(1)
    args_str = match.group(2).strip()
    
    if not args_str:
        return func_name, [], {}
    
    # Simple parser for arguments (handles basic cases)
    args = []
    current_arg = ""
    in_string = False
    string_char = None
    paren_depth = 0
    
    for char in args_str:
        if char in ('"', "'") and (not in_string or char == string_char):
            in_string = not in_string
            string_char = char if in_string else None
            current_arg += char
        elif char == '(' and not in_string:
            paren_depth += 1
            current_arg += char
        elif char == ')' and not in_string:
            paren_depth -= 1
            current_arg += char
        elif char == ',' and not in_string and paren_depth == 0:
            args.append(current_arg.strip())
            current_arg = ""
        else:
            current_arg += char
    
    if current_arg.strip():
        args.append(current_arg.strip())
    
    # Evaluate arguments
    parsed_args = []
    for arg in args:
        try:
            # Try to evaluate as Python literal
            parsed_args.append(eval(arg))
        except:
            # If evaluation fails, treat as string
            parsed_args.append(arg)
    
    return func_name, parsed_args, {}

def execute_function_call(function_call: str) -> tuple[bool, str]:
    func_name, args, kwargs = parse_function_call(function_call)
    
    function_map = {
        'tap': tap,
        'tap_element': tap_element, 
        'type_text': type_text,
        'press_enter': press_enter,
        'press_back': press_back,
        'press_key': press_key,
        'swipe': swipe,
        'scroll_down': scroll_down,
        'scroll_up': scroll_up,
        'launch_app': launch_app,
        'close_app': close_app,
        'clear_app_data': clear_app_data,
        'get_screen_size': get_screen_size,
        'screenshot': screenshot,
    }
    
    if func_name not in function_map:
        return False, f"Unknown function: {func_name}"
    
    func = function_map[func_name]
    try:
        func(*args, **kwargs)
    except Exception as e:
        return False, f"Error executing {func_name}: {e}"
    
    # Generate description
    if func_name == 'tap':
        return True, f"Tapped at coordinates: ({args[0]}, {args[1]})"
    elif func_name == 'type_text':
        print(f"Typed: {args[0]}")
        return True, f"Typed text: '{args[0]}'"
    elif func_name == 'press_enter':
        return "Pressed Enter"
    elif func_name == 'press_back':
        return "Pressed Back button"
    elif func_name == 'press_key':
        return f"Pressed key with keycode: {args[0]}"
    elif func_name == 'swipe':
        return f"Swiped from ({args[0]}, {args[1]}) to ({args[2]}, {args[3]})"
    elif func_name == 'scroll_down':
        return "Scrolled down"
    elif func_name == 'scroll_up':
        return "Scrolled up"
    elif func_name == 'launch_app':
        return f"Launched app: {args[0]}"
    elif func_name == 'close_app':
        return f"Closed app: {args[0]}"
    elif func_name == 'clear_app_data':
        return f"Cleared data for app: {args[0]}"
    elif func_name == 'screenshot':
        return f"Captured screenshot to: {args[0]}"
    else:
        return f"Executed {func_name}({', '.join(map(str, args))})"

def executor_agent(state: TestState) -> TestState:
    """
    Executor:
    Executes the latest planned action (as a function call string) via ADB,
    logs results, and captures screenshots.
    """
    print("--- EXECUTOR AGENT ---")
    
    if not state.plan:
        state.execution_log.append("[Executor] No plan to execute.")
        return state

    # Get the latest action (should be a function call string)
    current_action = state.plan[-1]
    
    if not isinstance(current_action, str):
        state.last_error = f"[Executor] Invalid action type: expected string, got {type(current_action)}"
        state.execution_log.append(state.last_error)
        return state

    try:
        print(f"[Executor] Executing: {current_action}")
        
        # Execute the function call
        description = execute_function_call(current_action)
        state.execution_log.append(f"[Executor] {description}")
        
        # Wait for UI to settle
        time.sleep(1)

        # Capture screenshot
        temp_screenshot_path = os.path.join(os.getcwd(), "temp_screenshot.png")
        get_latest_screenshot_b64(temp_screenshot_path)
        state.screenshot_path = temp_screenshot_path
        state.screenshot_history.append(temp_screenshot_path)

        state.last_error = None

    except Exception as e:
        state.last_error = str(e)
        state.execution_log.append(f"[Executor] Failed: {str(e)}")
        print(f"[Executor] Error: {e}")

    return state