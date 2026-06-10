"""Configuration loading for local DB Watchman runs."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class NvidiaSettings:
    base_url: str
    api_key: str
    model: str
    temperature: float
    top_p: float
    max_tokens: int
    reasoning_budget: int
    enable_thinking: bool

    @property
    def has_api_key(self) -> bool:
        return bool(self.api_key.strip())


def load_nvidia_settings(
    properties_path: str | Path = "config/local.properties",
) -> NvidiaSettings:
    """Load NVIDIA API settings from local properties and environment variables."""
    properties = _load_properties(Path(properties_path))

    api_key = (
        os.getenv("NVIDIA_API_KEY")
        or properties.get("nvidia.api_key")
        or ""
    ).strip()

    return NvidiaSettings(
        base_url=properties.get("nvidia.base_url", "https://integrate.api.nvidia.com/v1"),
        api_key=api_key,
        model=properties.get("nvidia.model", "nvidia/nemotron-3-ultra-550b-a55b"),
        temperature=float(properties.get("nvidia.temperature", "1")),
        top_p=float(properties.get("nvidia.top_p", "0.95")),
        max_tokens=int(properties.get("nvidia.max_tokens", "4096")),
        reasoning_budget=int(properties.get("nvidia.reasoning_budget", "2048")),
        enable_thinking=_parse_bool(properties.get("nvidia.enable_thinking", "true")),
    )


def mask_secret(value: str) -> str:
    if not value:
        return "<missing>"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


def _load_properties(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}

    properties: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        properties[key.strip()] = value.strip()
    return properties


def _parse_bool(value: str) -> bool:
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}
