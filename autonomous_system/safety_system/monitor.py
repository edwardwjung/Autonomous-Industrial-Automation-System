from __future__ import annotations

import time
from dataclasses import dataclass, field

from autonomous_system.config import Settings
from autonomous_system.shared.event_bus import Event, EventBus
from autonomous_system.shared.models import SafetyAlert, SensorReading


@dataclass
class SafetySystem:
    bus: EventBus
    settings: Settings
    active_alerts: dict[str, SafetyAlert] = field(default_factory=dict)

    async def run(self) -> None:
        sensor_q = self.bus.subscribe("sensor.reading")
        while True:
            event = await sensor_q.get()
            reading: SensorReading = event.payload["reading"]
            await self._evaluate(reading)

    async def _evaluate(self, reading: SensorReading) -> None:
        reasons: list[str] = []
        if reading.temperature_c >= self.settings.safety_temp_threshold_c:
            reasons.append(f"temperature {reading.temperature_c}C")
        if reading.vibration_mm_s >= self.settings.safety_vibration_threshold:
            reasons.append(f"vibration {reading.vibration_mm_s}mm/s")

        if not reasons:
            self.active_alerts.pop(reading.robot_id, None)
            return

        alert = SafetyAlert(robot_id=reading.robot_id, zone=reading.zone, reason=", ".join(reasons))
        self.active_alerts[reading.robot_id] = alert
        await self.bus.publish(Event(topic="safety.alert", payload={"alert": alert}, ts=time.time()))
        await self.bus.publish(
            Event(
                topic="safety.stop_robot",
                payload={"robot_id": reading.robot_id, "reason": alert.reason},
                ts=time.time(),
            )
        )
