import time
import os
import subprocess
from typing import Optional, Tuple, List, Union
import tempfile
import xml.etree.ElementTree as ET


ADB_PATH = os.path.expanduser("~/Library/Android/sdk/platform-tools/adb")
EMULATOR_PATH = os.path.expanduser("~/Library/Android/sdk/emulator/emulator")

class ADBError(Exception):
    pass


def _execute_adb_command_list(args: List[str], timeout: int = 30) -> subprocess.CompletedProcess:
    if not os.path.exists(ADB_PATH):
        raise ADBError(f"ADB executable not found at path: {ADB_PATH}")
    full_command_list = [ADB_PATH] + args
    return subprocess.run(full_command_list, shell=False, capture_output=True, text=True, timeout=timeout)

def _execute_adb_command_shell(cmd: str, timeout: int = 30) -> subprocess.CompletedProcess:
    if not os.path.exists(ADB_PATH):
        raise ADBError(f"ADB executable not found at path: {ADB_PATH}")
    full_cmd = f'"{ADB_PATH}" shell {cmd}'
    return subprocess.run(full_cmd, shell=True, capture_output=True, text=True, timeout=timeout)

def run_adb_command(cmd_args: Union[str, List[str]], timeout: int = 30) -> str:
    try:
        if isinstance(cmd_args, list):
            result = _execute_adb_command_list(cmd_args, timeout)
        else:
            result = _execute_adb_command_shell(cmd_args, timeout)

        if result.returncode != 0:
            raise ADBError(result.stderr.strip())
        return result.stdout.strip()
    except subprocess.TimeoutExpired:
        raise ADBError(f"ADB command timed out after {timeout}s")
    except Exception as e:
        raise ADBError(f"Unknown ADB error: {e}")

# -----------------  Utilities -----------------

def get_device_id() -> Optional[str]:
    try:
        output = run_adb_command(["devices"])
        lines = output.splitlines()[1:]
        for line in lines:
            if "\tdevice" in line:
                return line.split("\t")[0].strip()
        return None
    except ADBError:
        return None

def is_device_connected() -> bool:
    return get_device_id() is not None

def wait_for_device(timeout: int = 30) -> bool:
    start = time.time()
    while time.time() - start < timeout:
        if is_device_connected():
            return True
        time.sleep(1)
    return False

def adb(cmd: str) -> str:
    device_id = get_device_id()
    args = ["-s", device_id] if device_id else []
    args.append("shell")
    args.extend(cmd.split())
    return run_adb_command(args)

# ----------------- Core Actions -----------------

def tap(x: int, y: int):
    adb(f"input tap {x} {y}")
    time.sleep(0.5)

def clear_text_field(max_chars: int = 10):
    """
    Reliably clears the currently focused text field
    by moving cursor to end and backspacing.
    """
    adb("input keyevent 123")  
    time.sleep(0.1)

    for _ in range(max_chars):
        adb("input keyevent 67")
        time.sleep(0.01)


def type_text(text: str, x: int, y: int):
    tap(x, y)
    time.sleep(0.3)

    text_escaped = text.replace(" ", "%s")

    cmd = f"input text {text_escaped}"
    print(f"[type_text] Running ADB command: {cmd}")
    adb(cmd)
    time.sleep(0.5)
    press_enter()


def press_key(keycode: int):
    adb(f"input keyevent {keycode}")
    time.sleep(0.2)

def press_enter():
    press_key(66)

def press_back():
    press_key(4)

def swipe(start_x: int, start_y: int, end_x: int, end_y: int, duration_ms: int = 300):
    adb(f"input swipe {start_x} {start_y} {end_x} {end_y} {duration_ms}")
    time.sleep(0.5)

def scroll_down():
    w, h = get_screen_size()
    swipe(w//2, int(h*0.8), w//2, int(h*0.2))

def scroll_up():
    w, h = get_screen_size()
    swipe(w//2, int(h*0.2), w//2, int(h*0.8))

def launch_app(package_name: str):
    adb(f"monkey -p {package_name} -c android.intent.category.LAUNCHER 1")
    time.sleep(1)

def close_app(package_name: str):
    adb(f"am force-stop {package_name}")
    time.sleep(0.5)

def clear_app_data(package_name: str):
    adb(f"pm clear {package_name}")
    time.sleep(0.6)

def dump_ui_hierarchy(local_path: str = "ui_hierarchy.xml") -> bool:
    """Dump the current UI hierarchy to an XML file"""
    try:
        # UI to device
        adb("uiautomator dump /sdcard/ui_dump.xml")
        
        # pull to local
        run_adb_command(["pull", "/sdcard/ui_dump.xml", local_path])
        adb("rm /sdcard/ui_dump.xml")
        
        return os.path.exists(local_path)
    except Exception as e:
        print(f"[UI Dump] Error: {e}")
        return False

def get_tappable_elements(screenshot_path: str = None) -> str:
    """
    Get list of all tappable elements with their text and coordinates
    Returns formatted string suitable for LLM prompt
    """
    try:
        # UI hierarchy
        if not dump_ui_hierarchy("temp_ui_dump.xml"):
            return "Error: Could not dump UI hierarchy"
        
        # Parse XML
        tree = ET.parse("temp_ui_dump.xml")
        root = tree.getroot()
        
        elements = []
        element_count = 0
        
        for node in root.iter():
            # Get attributes
            clickable = node.get('clickable') == 'true'
            text = (node.get('text') or '').strip()
            content_desc = (node.get('content-desc') or '').strip()
            resource_id = (node.get('resource-id') or '').strip()
            class_name = (node.get('class') or '').strip()
            bounds = node.get('bounds', '')
            
            # Only include clickable elements or elements with text
            if (clickable or text or content_desc) and bounds:
                try:
                    coords = bounds.replace('][', ',').strip('[]').split(',')
                    x1, y1, x2, y2 = map(int, coords)
                    center_x = (x1 + x2) // 2
                    center_y = (y1 + y2) // 2
                    
                    # Create label for element
                    label = text or content_desc
                    if not label:
                        # Extract simple name from resource ID
                        label = resource_id.split('/')[-1] if resource_id else class_name.split('.')[-1]
                    
                    # Only add elements with meaningful labels
                    if label and len(label) > 0:
                        elements.append({
                            'label': label,
                            'x': center_x,
                            'y': center_y,
                            'clickable': clickable,
                            'class': class_name.split('.')[-1]
                        })
                        element_count += 1
                        
                except (ValueError, IndexError):
                    continue
        
        # Clean up temp file
        if os.path.exists("temp_ui_dump.xml"):
            os.remove("temp_ui_dump.xml")
        
        if not elements:
            return "No interactive elements found on screen"
        
        formatted = "Available UI Elements:\n"
        formatted += "=" * 50 + "\n"
        
        buttons = [e for e in elements if 'button' in e['class'].lower() or e['clickable']]
        texts = [e for e in elements if 'text' in e['class'].lower() and e not in buttons]
        others = [e for e in elements if e not in buttons and e not in texts]
        
        if buttons:
            formatted += "\nButtons:\n"
            for i, el in enumerate(buttons[:10]): 
                formatted += f"  [{i}] '{el['label']}' at ({el['x']}, {el['y']})\n"
        
        if texts:
            formatted += "\nText Elements:\n"
            for i, el in enumerate(texts[:10]):  
                formatted += f"  [{i}] '{el['label']}' at ({el['x']}, {el['y']})\n"
        
        if others:
            formatted += "\nOther Interactive Elements:\n"
            for i, el in enumerate(others[:5]):   
                formatted += f"  [{i}] '{el['label']}' at ({el['x']}, {el['y']})\n"
        
        formatted += "=" * 50
        
        return formatted
        
    except Exception as e:
        return f"Error getting UI elements: {e}"

def find_element_by_text(text: str, partial: bool = True) -> Optional[Tuple[int, int]]:
    """
    Find a clickable element by its text and return center coordinates.
    Prefers clickable elements first, then fallback to any element with matching text.
    """
    try:
        if not dump_ui_hierarchy("temp_ui_dump.xml"):
            return None

        tree = ET.parse("temp_ui_dump.xml")
        root = tree.getroot()

        clickable_match = None
        fallback_match = None

        for node in root.iter():
            node_text = (node.get('text') or '').strip()
            node_desc = (node.get('content-desc') or '').strip()
            clickable = node.get('clickable') == 'true'
            bounds = node.get('bounds')

            if not bounds:
                continue

            # check for match
            if partial:
                match = text.lower() in node_text.lower() or text.lower() in node_desc.lower()
            else:
                match = text == node_text or text == node_desc

            if match:
                coords = bounds.replace('][', ',').strip('[]').split(',')
                x1, y1, x2, y2 = map(int, coords)
                center_x = (x1 + x2) // 2
                center_y = (y1 + y2) // 2

                if clickable and clickable_match is None:
                    clickable_match = (center_x, center_y)
                elif fallback_match is None:
                    fallback_match = (center_x, center_y)

        if os.path.exists("temp_ui_dump.xml"):
            os.remove("temp_ui_dump.xml")
        return clickable_match or fallback_match

    except Exception as e:
        print(f"[Find Element] Error: {e}")
        return None


def tap_element(text: str, partial: bool = True) -> bool:
    """
    Find and tap an element by its text, preferring clickable elements first.
    """
    coords = find_element_by_text(text, partial)

    if coords:
        x, y = coords
        tap(x, y)
        print(f"[tap_element] Tapped '{text}' at ({x}, {y})")
        return True
    else:
        print(f"[tap_element] Could not find element with text: '{text}'")
        return False

    

def get_screen_size() -> Tuple[int,int]:
    try:
        output = adb("wm size")
        size_str = output.split(":")[-1].strip()
        width, height = map(int, size_str.split("x"))
        return width, height
    except Exception:
        return 1080, 2400

def screenshot(output_path: str):
    """Take a screenshot from the device and save locally."""
    tmp_device_path = "/sdcard/temp_screenshot.png"

    try:
        # take screenshot on device
        result = adb(f"screencap -p {tmp_device_path}")
        if result is None:
            raise ADBError("Failed to run screencap on device")

        # pull file to local 
        run_adb_command(["pull", tmp_device_path, output_path])        
        time.sleep(0.2)
        adb(f"rm {tmp_device_path}")

        if not os.path.exists(output_path) or os.path.getsize(output_path) == 0:
            raise ADBError("Screenshot file empty after pulling from device")

    except Exception as e:
        raise ADBError(f"Error taking screenshot: {e}")