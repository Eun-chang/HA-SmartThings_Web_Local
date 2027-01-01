"""Select entities for SmartThings Web."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from .location_automation import LocationModeSelectLogic, has_location_modes
from . import SmartThingsWebConfigEntry
from .command_controls import CatalogCommandEntityMixin, catalog_commands, command_suffix
from .bridge_client import BridgeClientError, bridge_error_message
from .entity import SmartThingsWebDeviceEntity
from .local_fan import async_send_local_fan
from .local_tv import (
    TV_SOURCE_SUFFIX, owner_tv_source, owner_tv_source_options,
    async_owner_tv_select_source,
)
from .models import (
    BridgeControl,
    BridgeDevice,
    SmartThingsWebRuntime,
    control_label,
    safe_observed_control,
    select_controls,
    LOCAL_FAN_TRANSPORT,
    local_fan_mode_control,
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: SmartThingsWebConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Create select entities from observed enumerated controls with options."""
    runtime = entry.runtime_data
    known: set[str] = set()

    def discover() -> None:
        entities = []
        for device in runtime.inventory.devices.values():
            if device.location_id != runtime.location_id:
                continue
            if owner_tv_source_options(device):
                unique_id = f"{device.device_id}_{TV_SOURCE_SUFFIX}"
                if unique_id not in known:
                    known.add(unique_id)
                    entities.append(SmartThingsWebTVSourceSelect(runtime, device))
            for control in select_controls(device):
                unique_id = f"{device.device_id}_select_{control.control_id}"
                if unique_id in known:
                    continue
                known.add(unique_id)
                entities.append(SmartThingsWebSelect(runtime, device, control))
            for command in catalog_commands(device, "select"):
                unique_id = f"{device.device_id}_{command_suffix('select', command)}"
                if unique_id not in known:
                    known.add(unique_id)
                    entities.append(SmartThingsWebCommandSelect(runtime, device, command))
        if has_location_modes(runtime) and "location_mode" not in known:
            known.add("location_mode")
            entities.append(SmartThingsWebLocationModeSelect(runtime))
        if entities:
            async_add_entities(entities)

    discover()
    entry.async_on_unload(runtime.subscribe(discover))


class SmartThingsWebSelect(SmartThingsWebDeviceEntity, SelectEntity):
    """One observed enumerated SmartThings control."""

    def __init__(
        self,
        runtime: SmartThingsWebRuntime,
        device: BridgeDevice,
        control: BridgeControl,
    ) -> None:
        self.control = control
        super().__init__(
            runtime,
            device,
            f"select_{control.control_id}",
            control_label(control, control.attribute or "Option"),
        )
        self._attr_options = list(control.options)

    @property
    def available(self) -> bool:
        """Stay available only while the exact observed option control exists."""
        return super().available and self._current_control is not None

    @property
    def current_option(self) -> str | None:
        """Return the current selected value from pushed state."""
        control = self._current_control
        if control is None or control.attribute is None:
            return None
        device = self.bridge_device
        if device is None:
            return None
        for state in device.states.values():
            if (
                state.attribute == control.attribute
                and (control.component is None or state.component == control.component)
                and isinstance(state.value, str)
            ):
                return state.value
        return None

    @property
    def options(self) -> list[str]:
        """Return the latest exact options from the observed web control."""
        control = self._current_control
        return list(control.options) if control is not None else []

    async def async_select_option(self, option: str) -> None:
        """Set an option without optimistic state mutation."""
        if option not in self.options:
            raise HomeAssistantError("SmartThings Web select option is invalid")
        control = self._current_control
        if control is None:
            raise HomeAssistantError("SmartThings Web select control is unavailable")
        if control.transport == LOCAL_FAN_TRANSPORT:
            await async_send_local_fan(self, control, option)
            return
        try:
            await self.runtime.client.async_execute_command(
                target_type="device",
                target_id=self.device_id,
                component=control.component,
                capability=control.capability,
                attribute=control.attribute,
                control_id=control.control_id,
                control_label=control.label,
                command="setOption",
                arguments=[option],
            )
        except BridgeClientError as err:
            raise HomeAssistantError(bridge_error_message("select command", err)) from err

    @property
    def _current_control(self) -> BridgeControl | None:
        device = self.bridge_device
        if device is None:
            return None
        if self.control.transport == LOCAL_FAN_TRANSPORT:
            return local_fan_mode_control(device)
        control = device.controls.get(self.control.control_id)
        return (
            control
            if control is not None
            and control.kind == "enumerated"
            and safe_observed_control(control)
            else None
        )


class SmartThingsWebCommandSelect(CatalogCommandEntityMixin, SmartThingsWebDeviceEntity, SelectEntity):
    """Exact enum command input, separate from observed device state."""

    _command_kind = "select"

    @property
    def options(self) -> list[str]:
        command = self._current_descriptor
        return list(command.arguments[0].schema["enum"]) if command else []

    @property
    def current_option(self) -> None:
        return None

    async def async_select_option(self, option: str) -> None:
        if not isinstance(option, str) or option not in self.options:
            raise HomeAssistantError("SmartThings Web catalog option is invalid")
        await self._async_send([option])


class SmartThingsWebLocationModeSelect(LocationModeSelectLogic, SelectEntity):
    """SmartThings location mode (Home, Away, Night...)."""


class SmartThingsWebTVSourceSelect(SmartThingsWebDeviceEntity, SelectEntity):
    """Expose the existing native TV source routing on the same device page."""

    def __init__(self, runtime, device):
        super().__init__(runtime, device, TV_SOURCE_SUFFIX, "외부입력")
        self._attr_entity_picture = None
        self._attr_icon = "mdi:video-input-hdmi"

    @property
    def available(self) -> bool:
        return super().available and bool(self.options)

    @property
    def options(self) -> list[str]:
        return owner_tv_source_options(self.bridge_device)

    @property
    def current_option(self) -> str | None:
        source = owner_tv_source(self.bridge_device)
        return source if source in self.options else None

    async def async_select_option(self, option: str) -> None:
        if not self.available or option not in self.options:
            raise HomeAssistantError("TV source option is unavailable")
        await async_owner_tv_select_source(self, option)
