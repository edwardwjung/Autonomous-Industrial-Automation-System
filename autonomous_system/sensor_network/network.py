from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass

from autonomous_system.config import Settings
from autonomous_system.shared.event_bus import Event, EventBus
from autonomous_system.shared.models import Robot, RobotStatus, SensorReading


@dataclass
class SensorNetwork:
    bus: EventBus
    robots: dict[str, Robot]
    settings: Settings

    async def run(self) -> None:
        while True:
            for robot in self.robots.values():
                reading = self._generate_reading(robot)
                await self.bus.publish(Event(topic="sensor.reading", payload={"reading": reading}, ts=time.time()))
            await asyncio.sleep(self.settings.sensor_period_seconds)

    def _generate_reading(self, robot: Robot) -> SensorReading:
        base_temp = 60.0 if robot.status == RobotStatus.IDLE else 72.0
        base_vibration = 2.0 if robot.status == RobotStatus.IDLE else 4.5
        base_current = 5.0 if robot.status == RobotStatus.IDLE else 11.0

        # Inject rare anomaly to exercise predictive maintenance/safety flow.
        anomaly = random.random() < 0.04
        temp = base_temp + random.uniform(-3.0, 6.0) + (18.0 if anomaly else 0.0)
        vibration = base_vibration + random.uniform(-0.7, 1.3) + (5.0 if anomaly else 0.0)
        current = base_current + random.uniform(-0.8, 1.4)

        return SensorReading(
            robot_id=robot.robot_id,
            zone=robot.zone,
            temperature_c=round(temp, 2),
            vibration_mm_s=round(vibration, 2),
            current_a=round(current, 2),
        )
