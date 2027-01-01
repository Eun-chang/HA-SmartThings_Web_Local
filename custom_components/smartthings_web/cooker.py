"""Read-only derived rice-cooker status from reported state and mode."""
from __future__ import annotations
from .models import BridgeDevice, BridgeState

COOKER_BINARY_NAMES = {
    "cooker_running": "작동 중",
    "cooker_cooking": "취사 중",
    "cooker_keep_warm": "보온 중",
}
COOKER_STATUS_SUFFIX = "cooker_operation_status"
COOKER_LABELS = {
    "cooking": "취사 중",
    "keepWarm": "보온 중",
    "reheating": "재가열 중",
    "autoClean": "자동세척 중",
    "soakInnerPot": "내솥 불림 중",
}


def cooker_binding(device: BridgeDevice | None) -> tuple[BridgeState, BridgeState] | None:
    """Match the exact cooker attributes on one unambiguous component."""
    if device is None:
        return None
    states = [item for item in device.states.values() if item.attribute == "cookerState"]
    modes = [item for item in device.states.values() if item.attribute == "cookerMode"]
    if len(states) != 1 or len(modes) != 1 or states[0].component != modes[0].component:
        return None
    return states[0], modes[0]


def cooker_suffixes(device: BridgeDevice) -> tuple[str, ...]:
    return (*COOKER_BINARY_NAMES, COOKER_STATUS_SUFFIX) if cooker_binding(device) else ()


def cooker_binary_value(device: BridgeDevice | None, suffix: str) -> bool | None:
    binding = cooker_binding(device)
    if binding is None or suffix not in COOKER_BINARY_NAMES:
        return None
    state, mode = (item.value for item in binding)
    if state == "ready":
        return False
    if state != "running":
        return None
    if suffix == "cooker_running":
        return True
    if not isinstance(mode, str) or mode not in COOKER_LABELS:
        return None
    return mode == ("cooking" if suffix == "cooker_cooking" else "keepWarm")


def cooker_status(device: BridgeDevice | None) -> str | None:
    binding = cooker_binding(device)
    if binding is None:
        return None
    state, mode = (item.value for item in binding)
    if state == "ready":
        return "대기 중"
    if state == "running" and isinstance(mode, str):
        return COOKER_LABELS.get(mode)
    return None
