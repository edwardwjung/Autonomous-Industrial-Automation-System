from __future__ import annotations

import asyncio
import time
from collections import deque
from dataclasses import dataclass, field

from autonomous_system.shared.event_bus import Event, EventBus
from autonomous_system.shared.models import Robot, RobotStatus, Task, TaskStatus


@dataclass
class TaskScheduler:
    bus: EventBus
    robots: dict[str, Robot]
    pending_tasks: deque[Task] = field(default_factory=deque)

    async def run(self) -> None:
        state_q = self.bus.subscribe("robot.state_changed")
        fail_q = self.bus.subscribe("robot.task_failed")

        await self._dispatch_available()

        while True:
            state_task = asyncio.create_task(state_q.get())
            fail_task = asyncio.create_task(fail_q.get())
            done, pending = await asyncio.wait([state_task, fail_task], return_when=asyncio.FIRST_COMPLETED)
            for task in pending:
                task.cancel()

            event = next(iter(done)).result()
            if event.topic == "robot.task_failed":
                await self._requeue_failed(event.payload)
            await self._dispatch_available()

    async def _dispatch_available(self) -> None:
        for robot in self.robots.values():
            if not self.pending_tasks:
                return
            if robot.status != RobotStatus.IDLE:
                continue
            task = self._pop_next_task(robot.zone)
            if not task:
                continue
            task.status = TaskStatus.ASSIGNED
            await self.bus.publish(
                Event(
                    topic="scheduler.task_assigned",
                    payload={"task": task, "robot_id": robot.robot_id},
                    ts=time.time(),
                )
            )

    def _pop_next_task(self, zone: str) -> Task | None:
        zone_tasks = [t for t in self.pending_tasks if t.zone == zone]
        if not zone_tasks:
            return None

        zone_tasks.sort(key=lambda t: (-t.priority, t.deadline_epoch or float("inf")))
        selected = zone_tasks[0]
        self.pending_tasks.remove(selected)
        return selected

    async def _requeue_failed(self, payload: dict) -> None:
        task_id = payload["task_id"]
        reason = payload.get("reason", "unknown")
        if reason == "robot_stopped":
            return
        # In this MVP we only requeue soft failures; hard safety stops are terminal.
        task = Task(task_id=task_id, zone="assembly", estimated_seconds=3, priority=2)
        task.status = TaskStatus.PENDING
        self.pending_tasks.appendleft(task)
