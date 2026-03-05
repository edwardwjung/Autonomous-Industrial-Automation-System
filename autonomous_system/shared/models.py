from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class RobotStatus(str, Enum):
    IDLE = "idle"
    BUSY = "busy"
    STOPPED = "stopped"


class TaskStatus(str, Enum):
    PENDING = "pending"
    ASSIGNED = "assigned"
    COMPLETE = "complete"
    FAILED = "failed"


@dataclass
class Robot:
    robot_id: str
    zone: str
    status: RobotStatus = RobotStatus.IDLE
    active_task_id: str | None = None


@dataclass
class Task:
    task_id: str
    zone: str
    estimated_seconds: int
    priority: int = 1
    deadline_epoch: float | None = None
    status: TaskStatus = TaskStatus.PENDING


@dataclass
class SensorReading:
    robot_id: str
    zone: str
    temperature_c: float
    vibration_mm_s: float
    current_a: float


@dataclass
class SafetyAlert:
    robot_id: str
    zone: str
    reason: str


@dataclass
class KPIState:
    completed_tasks: int = 0
    failed_tasks: int = 0
    active_alerts: int = 0
    avg_temp_c: float = 0.0
    throughput_per_minute: float = 0.0
    maintenance_candidates: list[str] = field(default_factory=list)
