from __future__ import annotations

import asyncio
import time
from collections import deque

from autonomous_system.config import DEFAULT_SETTINGS
from autonomous_system.dashboard.console import Dashboard
from autonomous_system.optimization_engine.engine import OptimizationEngine
from autonomous_system.robot_controller.controller import RobotController
from autonomous_system.safety_system.monitor import SafetySystem
from autonomous_system.sensor_network.network import SensorNetwork
from autonomous_system.shared.event_bus import EventBus
from autonomous_system.shared.models import Robot, Task
from autonomous_system.task_scheduler.scheduler import TaskScheduler


def build_robots() -> dict[str, Robot]:
    return {
        "R-01": Robot(robot_id="R-01", zone="assembly"),
        "R-02": Robot(robot_id="R-02", zone="assembly"),
        "R-03": Robot(robot_id="R-03", zone="packaging"),
    }


def build_initial_tasks() -> list[Task]:
    now = time.time()
    return [
        Task(task_id=f"A-{idx:03}", zone="assembly", estimated_seconds=2 + (idx % 3), priority=2)
        for idx in range(1, 11)
    ] + [
        Task(
            task_id=f"P-{idx:03}",
            zone="packaging",
            estimated_seconds=2 + (idx % 4),
            priority=1,
            deadline_epoch=now + 120,
        )
        for idx in range(1, 7)
    ]


async def run_simulation() -> None:
    settings = DEFAULT_SETTINGS
    robots = build_robots()
    tasks = build_initial_tasks()
    bus = EventBus()

    services = [
        RobotController(bus=bus, robots=robots),
        SensorNetwork(bus=bus, robots=robots, settings=settings),
        TaskScheduler(bus=bus, robots=robots, pending_tasks=deque(tasks)),
        SafetySystem(bus=bus, settings=settings),
        OptimizationEngine(bus=bus),
        Dashboard(bus=bus, settings=settings, robots=robots),
    ]

    running = [asyncio.create_task(service.run()) for service in services]

    try:
        await asyncio.sleep(settings.simulation_seconds)
    finally:
        for task in running:
            task.cancel()
        await asyncio.gather(*running, return_exceptions=True)


if __name__ == "__main__":
    asyncio.run(run_simulation())
