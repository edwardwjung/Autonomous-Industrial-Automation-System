from __future__ import annotations

import time
import asyncio
from collections import defaultdict, deque
from dataclasses import dataclass, field

from autonomous_system.shared.event_bus import Event, EventBus
from autonomous_system.shared.models import KPIState, SensorReading


@dataclass
class OptimizationEngine:
    bus: EventBus
    kpi_state: KPIState = field(default_factory=KPIState)
    _vibration_history: dict[str, deque[float]] = field(default_factory=lambda: defaultdict(lambda: deque(maxlen=10)))
    _temp_history: deque[float] = field(default_factory=lambda: deque(maxlen=30))
    _window_start: float = field(default_factory=time.time)

    async def run(self) -> None:
        completed_q = self.bus.subscribe("robot.task_completed")
        failed_q = self.bus.subscribe("robot.task_failed")
        sensor_q = self.bus.subscribe("sensor.reading")
        alert_q = self.bus.subscribe("safety.alert")

        while True:
            done, pending = await asyncio.wait(
                [
                    asyncio.create_task(completed_q.get()),
                    asyncio.create_task(failed_q.get()),
                    asyncio.create_task(sensor_q.get()),
                    asyncio.create_task(alert_q.get()),
                ],
                return_when=asyncio.FIRST_COMPLETED,
            )
            for task in pending:
                task.cancel()
            event = next(iter(done)).result()
            await self._process_event(event)

    async def _process_event(self, event: Event) -> None:
        if event.topic == "robot.task_completed":
            self.kpi_state.completed_tasks += 1
        elif event.topic == "robot.task_failed":
            self.kpi_state.failed_tasks += 1
        elif event.topic == "safety.alert":
            self.kpi_state.active_alerts += 1
        elif event.topic == "sensor.reading":
            reading: SensorReading = event.payload["reading"]
            self._temp_history.append(reading.temperature_c)
            self._vibration_history[reading.robot_id].append(reading.vibration_mm_s)
            await self._predict_maintenance(reading.robot_id)

        self._refresh_kpis()
        await self.bus.publish(Event(topic="optimization.kpi", payload={"kpi": self.kpi_state}, ts=time.time()))

    async def _predict_maintenance(self, robot_id: str) -> None:
        window = self._vibration_history[robot_id]
        if len(window) < 6:
            return
        avg = sum(window) / len(window)
        if avg > 6.5 and robot_id not in self.kpi_state.maintenance_candidates:
            self.kpi_state.maintenance_candidates.append(robot_id)
            await self.bus.publish(
                Event(
                    topic="optimization.maintenance_hint",
                    payload={"robot_id": robot_id, "reason": f"high vibration trend ({avg:.2f}mm/s)"},
                    ts=time.time(),
                )
            )

    def _refresh_kpis(self) -> None:
        elapsed_minutes = max((time.time() - self._window_start) / 60.0, 0.01)
        self.kpi_state.throughput_per_minute = round(self.kpi_state.completed_tasks / elapsed_minutes, 2)
        if self._temp_history:
            self.kpi_state.avg_temp_c = round(sum(self._temp_history) / len(self._temp_history), 2)
