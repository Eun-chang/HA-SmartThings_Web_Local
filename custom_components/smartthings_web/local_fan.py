"""Execute validated local fan catalog bindings without fabricated state."""
from homeassistant.exceptions import HomeAssistantError
from .local_settings import SETTINGS
from .bridge_client import BridgeClientError, bridge_error_message


async def async_send_local_fan(entity, control, value):
    command = control.commands[0]
    if command == "setFanSpeed":
        if (type(value) not in (int, float) or not float(value).is_integer()
                or not control.minimum <= value <= control.maximum):
            raise HomeAssistantError("Fan speed is outside the verified range")
        value = int(value)
    elif command == "setMode":
        if value not in control.options:
            raise HomeAssistantError("Fan mode is not supported")
    else:
        raise HomeAssistantError("Unknown local fan command")
    try:
        await entity.runtime.client.async_execute_command(
            target_type="device", target_id=entity.device_id,
            component=control.component, capability=control.capability,
            command=command, arguments=[value],
            require_advanced=True, confirm=False,
        )
    except BridgeClientError as err:
        # Existing, owner-configured virtual dimmer route; only on an explicit
        # unsupported command, never after a timeout or uncertain execution.
        if (str(err) == "unsupported_command" and command == "setFanSpeed"
                and entity.device_id == SETTINGS.fan_fallback_device
                and SETTINGS.fan_fallback_script
                and entity.hass.services.has_service("script", SETTINGS.fan_fallback_script)):
            await entity.hass.services.async_call(
                "script", SETTINGS.fan_fallback_script,
                {"requested_percentage": round(value * 100 / SETTINGS.fan_speeds[entity.device_id])}, blocking=True,
            )
            return
        raise HomeAssistantError(bridge_error_message("fan command", err)) from err
