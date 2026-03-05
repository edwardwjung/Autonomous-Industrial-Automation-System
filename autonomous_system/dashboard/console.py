from __future__ import annotations

import asyncio
from dataclasses import dataclass, field

from autonomous_system.config import Settings
from autonomous_system.shared.event_bus import EventBus
from autonomous_system.shared.models import KPIState, Robot


@dataclass
class Dashboard:
    bus: EventBus
    settings: Settings
    robots: dict[str, Robot]
    kpi: KPIState = field(default_factory=KPIState)
    alerts: list[str] = field(default_factory=list)

    async def run(self) -> None:
        kpi_q = self.bus.subscribe("optimization.kpi")
        alert_q = self.bus.subscribe("safety.alert")
        hint_q = self.bus.subscribe("optimization.maintenance_hint")

        asyncio.create_task(self._consume_kpi(kpi_q))
        asyncio.create_task(self._consume_alerts(alert_q))
        asyncio.create_task(self._consume_hints(hint_q))

        while True:
            self._render()
            await asyncio.sleep(self.settings.dashboard_period_seconds)

    async def _consume_kpi(self, queue):
        while True:
            event = await queue.get()
            self.kpi = event.payload["kpi"]

    async def _consume_alerts(self, queue):
        while True:
            event = await queue.get()
            alert = event.payload["alert"]
            self.alerts.append(f"{alert.robot_id} [{alert.zone}] {alert.reason}")
            self.alerts = self.alerts[-5:]

    async def _consume_hints(self, queue):
        while True:
            event = await queue.get()
            payload = event.payload
            self.alerts.append(f"Maintenance hint: {payload['robot_id']} -> {payload['reason']}")
            self.alerts = self.alerts[-5:]

    def _render(self) -> None:
        robot_line = " | ".join(
            [f"{r.robot_id}:{r.status.value}{'('+r.active_task_id+')' if r.active_task_id else ''}" for r in self.robots.values()]
        )
        print("\n=== Factory Dashboard ===")
        print(f"Robots: {robot_line}")
        print(
            "KPIs: "
            f"completed={self.kpi.completed_tasks}, "
            f"failed={self.kpi.failed_tasks}, "
            f"throughput/min={self.kpi.throughput_per_minute}, "
            f"avg_temp={self.kpi.avg_temp_c}C"
        )
        if self.kpi.maintenance_candidates:
            print(f"Maintenance candidates: {', '.join(self.kpi.maintenance_candidates)}")
        if self.alerts:
            print("Recent alerts:")
            for alert in self.alerts:
                print(f"- {alert}")
