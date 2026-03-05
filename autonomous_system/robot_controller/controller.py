from __future__ import annotations

import asyncio
import random
import time
from dataclasses import dataclass

from autonomous_system.shared.event_bus import Event, EventBus
from autonomous_system.shared.models import Robot, RobotStatus


@dataclass
class RobotController:
    bus: EventBus
    robots: dict[str, Robot]

    async def run(self) -> None:
        assignment_q = self.bus.subscribe("scheduler.task_assigned")
        stop_q = self.bus.subscribe("safety.stop_robot")
        while True:
            assignment_task = asyncio.create_task(assignment_q.get())
            stop_task = asyncio.create_task(stop_q.get())
            done, pending = await asyncio.wait(
                [assignment_task, stop_task], return_when=asyncio.FIRST_COMPLETED
            )
            for task in pending:
                task.cancel()

            event = next(iter(done)).result()
            if event.topic == "scheduler.task_assigned":
                await self._handle_assignment(event)
            elif event.topic == "safety.stop_robot":
                await self._stop_robot(event.payload["robot_id"], event.payload["reason"])

    async def _handle_assignment(self, event: Event) -> None:
        robot_id = event.payload["robot_id"]
        task = event.payload["task"]
        robot = self.robots[robot_id]
        if robot.status == RobotStatus.STOPPED:
            await self.bus.publish(
                Event(
                    topic="robot.task_failed",
                    payload={"task_id": task.task_id, "robot_id": robot_id, "reason": "robot_stopped"},
                    ts=time.time(),
                )
            )
            return

        robot.status = RobotStatus.BUSY
        robot.active_task_id = task.task_id
        await self.bus.publish(
            Event(
                topic="robot.state_changed",
                payload={"robot": robot},
                ts=time.time(),
            )
        )

        asyncio.create_task(self._execute_task(robot, task.task_id, task.estimated_seconds))

    async def _execute_task(self, robot: Robot, task_id: str, base_duration: int) -> None:
        await asyncio.sleep(max(1, base_duration + random.randint(-1, 2)))
        if robot.status == RobotStatus.STOPPED:
            return

        robot.status = RobotStatus.IDLE
        robot.active_task_id = None
        await self.bus.publish(Event(topic="robot.task_completed", payload={"task_id": task_id, "robot_id": robot.robot_id}, ts=time.time()))
        await self.bus.publish(Event(topic="robot.state_changed", payload={"robot": robot}, ts=time.time()))

    async def _stop_robot(self, robot_id: str, reason: str) -> None:
        robot = self.robots[robot_id]
        if robot.status == RobotStatus.STOPPED:
            return
        active_task = robot.active_task_id
        robot.status = RobotStatus.STOPPED
        robot.active_task_id = None
        await self.bus.publish(Event(topic="robot.state_changed", payload={"robot": robot}, ts=time.time()))
        if active_task:
            await self.bus.publish(
                Event(
                    topic="robot.task_failed",
                    payload={"task_id": active_task, "robot_id": robot_id, "reason": reason},
                    ts=time.time(),
                )
            )
