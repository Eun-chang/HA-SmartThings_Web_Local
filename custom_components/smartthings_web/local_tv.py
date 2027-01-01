"""Owner TV controls shared by native media player and device-page entities."""
from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError

from .bridge_client import BridgeClientError, bridge_error_message
from .local_settings import SETTINGS
from .models import BridgeCommandDescriptor, BridgeDevice



def _owner_tv_input(device: BridgeDevice | None) -> BridgeCommandDescriptor | None:
    """Use the catalog command paired with the observed inputSource state."""
    if device is None or device.device_id != SETTINGS.tv_device:
        return None
    if (SETTINGS.tv_component, SETTINGS.tv_input_capability, "inputSource") not in device.states:
        return None
    matches = [
        descriptor for descriptor in device.commands
        if descriptor.component == SETTINGS.tv_component
        and descriptor.capability == SETTINGS.tv_input_capability
        and descriptor.command == "setInputSource"
        and descriptor.transport == "advanced"
        and len(descriptor.arguments) == 1
        and descriptor.arguments[0].required
        and not descriptor.arguments[0].sensitive
        and descriptor.arguments[0].schema.get("type") == "string"
    ]
    return matches[0] if len(matches) == 1 else None


TV_SOURCE_SUFFIX = "tv_input_source"
_TV_REMOTE_KEYS = {"PLAY_BACK", "PLAY", "PAUSE"}


def owner_tv_extra_suffixes(device: BridgeDevice) -> tuple[str, ...]:
    # Preserve IDs during temporary incomplete discovery.
    return (TV_SOURCE_SUFFIX,) if device.device_id == SETTINGS.tv_device else ()


def owner_tv_source(device: BridgeDevice | None) -> str | None:
    if device is None or device.device_id != SETTINGS.tv_device:
        return None
    state = device.states.get((SETTINGS.tv_component, SETTINGS.tv_input_capability, "inputSource"))
    if state is not None and isinstance(state.value, str) and state.value:
        return SETTINGS.tv_source_labels.get(state.value, state.value)
    return None


def owner_tv_source_options(device: BridgeDevice | None) -> list[str]:
    return ([SETTINGS.tv_tuner_label] if SETTINGS.tv_tuner_entity else []) + list(SETTINGS.tv_source_arguments) if _owner_tv_input(device) is not None else []


async def async_owner_tv_select_source(entity, source: str) -> None:
    descriptor = _owner_tv_input(entity.bridge_device)
    if descriptor is None:
        raise HomeAssistantError("TV input command is unavailable")
    # The generic execute_command service does not pass an attribute.
    # For setInputSource the Bridge otherwise defaults to "switch"
    # and rejects the request before sending it to the device.
    # TV tuner selection was verified through the local Samsung integration.
    if SETTINGS.tv_tuner_entity and source == SETTINGS.tv_tuner_label:
        await entity.hass.services.async_call(
            "media_player", "select_source",
            {"entity_id": SETTINGS.tv_tuner_entity, "source": SETTINGS.tv_tuner_label}, blocking=True,
        )
        return
    raw = SETTINGS.tv_source_arguments.get(source)
    if raw is None:
        raise HomeAssistantError("TV source is not configured")
    enum = descriptor.arguments[0].schema.get("enum")
    if enum is not None and raw not in enum:
        raise HomeAssistantError("TV source is absent from the command catalog")
    try:
        await entity.runtime.client.async_execute_command(
            target_type="device", target_id=entity.device_id,
            component=descriptor.component, capability=descriptor.capability,
            attribute="inputSource", command=descriptor.command,
            arguments=[raw], require_advanced=True, confirm=False,
        )
    except BridgeClientError as err:
        raise HomeAssistantError(bridge_error_message("TV input command", err)) from err


def owner_tv_remote_key(device: BridgeDevice | None, key: str) -> BridgeCommandDescriptor | None:
    """Match the exact remote-control catalog and restrict it to playback keys."""
    if device is None or device.device_id != SETTINGS.tv_device or key not in _TV_REMOTE_KEYS:
        return None
    matches = [
        d for d in device.commands
        if (d.component, d.capability, d.command) == (SETTINGS.tv_component, SETTINGS.tv_remote_capability, "send")
    ]
    if len(matches) != 1:
        return None
    descriptor = matches[0]
    if descriptor.transport != "advanced" or len(descriptor.arguments) != 2:
        return None
    if any(o.component == descriptor.component and o.capability == descriptor.capability
           and o.command in (None, descriptor.command) for o in device.command_omissions):
        return None
    value, state = descriptor.arguments
    if (value.name != "keyValue" or not value.required or value.sensitive
            or value.schema.get("type") != "string"
            or not isinstance(value.schema.get("enum"), list)
            or key not in value.schema["enum"]
            or state.name != "keyState" or state.sensitive
            or state.schema.get("type") != "string"
            or not isinstance(state.schema.get("enum"), list)
            or "PRESS_AND_RELEASED" not in state.schema["enum"]):
        return None
    return descriptor


async def async_owner_tv_remote_key(entity, key: str) -> None:
    descriptor = owner_tv_remote_key(entity.bridge_device, key)
    if descriptor is None:
        raise HomeAssistantError("TV playback remote command is unavailable")
    # Match the user's verified execute_command call exactly: no state attribute,
    # no state comparison, no optimistic playback state and no duplicate retry.
    try:
        await entity.runtime.client.async_execute_command(
            target_type="device", target_id=entity.device_id,
            component=descriptor.component, capability=descriptor.capability,
            command="send", arguments=[key, "PRESS_AND_RELEASED"],
            require_advanced=True, confirm=False,
        )
    except BridgeClientError as err:
        raise HomeAssistantError(bridge_error_message("TV playback command", err)) from err
