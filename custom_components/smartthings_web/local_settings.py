"""Optional machine-local settings; never distributed with personal values."""
from dataclasses import dataclass, field, fields
import json
from pathlib import Path
import re

@dataclass
class LocalSettings:
    tv_device: str = ""
    tv_component: str = ""
    tv_input_capability: str = ""
    tv_remote_capability: str = ""
    tv_volume_capability: str = ""
    tv_mute_capability: str = ""
    tv_source_labels: dict[str, str] = field(default_factory=dict)
    tv_source_arguments: dict[str, str] = field(default_factory=dict)
    tv_tuner_label: str = ""
    tv_tuner_entity: str = ""
    fan_speeds: dict[str, int] = field(default_factory=dict)
    fan_fallback_device: str = ""
    fan_fallback_script: str = ""

SETTINGS = LocalSettings()

def configure(data):
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object")
    try:
        candidate = LocalSettings(**data)
    except TypeError:
        raise ValueError("Unknown local setting") from None
    for f in fields(candidate):
        value = getattr(candidate, f.name)
        if f.name == "fan_speeds":
            if not isinstance(value, dict) or any(not re.fullmatch(r"dev_[0-9]+", k) or type(v) is not int or not 1 <= v <= 10 for k,v in value.items()):
                raise ValueError("Invalid fan settings")
        elif f.name in ("tv_source_labels", "tv_source_arguments"):
            if not isinstance(value, dict) or any(not isinstance(k,str) or not isinstance(v,str) or not k or not v for k,v in value.items()):
                raise ValueError("Invalid source settings")
        elif not isinstance(value, str):
            raise ValueError("Invalid string setting")
    if candidate.tv_tuner_entity and (not re.fullmatch(r"media_player\.[a-z0-9_]+", candidate.tv_tuner_entity) or not candidate.tv_tuner_label):
        raise ValueError("Invalid tuner entity")
    if candidate.fan_fallback_script and (not re.fullmatch(r"[a-z0-9_]+", candidate.fan_fallback_script) or candidate.fan_fallback_device not in candidate.fan_speeds):
        raise ValueError("Invalid fan fallback")
    for f in fields(candidate):
        setattr(SETTINGS, f.name, getattr(candidate, f.name))

def load_settings(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    configure(data)
