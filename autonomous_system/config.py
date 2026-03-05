from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    simulation_seconds: int = 35
    sensor_period_seconds: float = 1.0
    dashboard_period_seconds: float = 2.0
    safety_temp_threshold_c: float = 85.0
    safety_vibration_threshold: float = 8.0


DEFAULT_SETTINGS = Settings()
