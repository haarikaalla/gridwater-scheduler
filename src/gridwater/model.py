"""Validated inputs. Time is integer slots; all energy is kWh and water litres."""
from dataclasses import dataclass, field
import numpy as np


@dataclass(frozen=True)
class PowerMode:
    name: str
    power_ratio: float = 1.0
    slowdown: float = 1.0

    def __post_init__(self):
        if not (0 < self.power_ratio <= 1 and self.slowdown >= 1):
            raise ValueError("Power ratio must be (0,1], slowdown >= 1")


@dataclass(frozen=True)
class Job:
    id: str
    release: int
    deadline: int
    duration: int
    gpus: int = 1
    memory_gb: float = 8.0
    kw_per_gpu: float = 0.3
    model: str = "model:v1"
    tenant: str = "public"
    model_gb: float = 2.0
    home: int = 0
    actual_duration: int | None = None

    def __post_init__(self):
        if not all(isinstance(v, int) for v in (self.release, self.deadline, self.duration, self.gpus)):
            raise ValueError("Slot indices, duration and GPU requests must be integers")
        if self.actual_duration is not None and (not isinstance(self.actual_duration, int) or self.actual_duration < 1):
            raise ValueError("actual_duration must be a positive integer when provided")
        if self.release < 0 or self.deadline <= self.release or self.duration < 1 or self.gpus < 1:
            raise ValueError("Invalid job times or resources")
        if not all(np.isfinite(v) and v >= 0 for v in (self.memory_gb, self.kw_per_gpu, self.model_gb)):
            raise ValueError("Job resources must be finite and nonnegative")

    @property
    def cache_key(self):
        return f"{self.tenant}/{self.model}"


@dataclass(frozen=True)
class Site:
    name: str
    gpus: int = 4
    memory_gb: float = 64
    idle_kw: float = 0.1
    daily_water_l: float = 12
    cache_gb: float = 8
    load_gb_per_slot: float = 4
    transfer_kwh_per_gb: float = 0.002
    transfer_cost_per_gb: float = 0.01
    scarcity: float = 1

    def __post_init__(self):
        if self.gpus < 1 or self.memory_gb <= 0 or self.load_gb_per_slot <= 0:
            raise ValueError("Invalid site capacity")
        for k in ('idle_kw', 'daily_water_l', 'cache_gb', 'transfer_kwh_per_gb', 'transfer_cost_per_gb', 'scarcity'):
            if not np.isfinite(getattr(self, k)) or getattr(self, k) < 0:
                raise ValueError(f"Invalid site {k}")


@dataclass
class Environment:
    # [time, region, variable]: background kW, PUE, WUE litres / IT kWh
    values: np.ndarray
    grid_cap_kw: np.ndarray
    carbon_kg_per_kwh: np.ndarray
    price_per_kwh: np.ndarray
    indirect_l_per_kwh: np.ndarray
    slot_hours: float = 1
    slots_per_day: int = 24
    provenance: dict = field(default_factory=lambda: {"kind": "synthetic"})

    def __post_init__(self):
        self.values = np.asarray(self.values, dtype=float)
        if self.values.ndim != 3 or self.values.shape[2] != 3:
            raise ValueError("values must have shape [time, sites, 3]")
        if not np.all(np.isfinite(self.values)) or np.any(self.values < 0) or np.any(self.values[:, :, 1] < 1):
            raise ValueError("Invalid environmental observations")
        for name in ('grid_cap_kw', 'carbon_kg_per_kwh', 'price_per_kwh', 'indirect_l_per_kwh'):
            arr = np.asarray(getattr(self, name), dtype=float)
            if arr.shape != self.values.shape[:2] or not np.all(np.isfinite(arr)) or np.any(arr < 0):
                raise ValueError(f"Invalid {name}")
            setattr(self, name, arr)
        if self.slot_hours <= 0 or self.slots_per_day < 1:
            raise ValueError("Invalid time resolution")


@dataclass
class Policy:
    name: str = 'joint-risk'
    risk: str = 'joint'
    strategy: str = 'milp'
    horizon: int = 12
    energy_weight: float = 1
    water_weight: float = 0.3
    carbon_weight: float = 0
    cost_weight: float = 0
    grid_weight: float = 0
    delay_weight: float = 0.02
    cache: bool = False
    power_modes: tuple = (PowerMode('nominal'),)
    time_limit: float = 5
    water_target_l: float | None = None
    max_site_it_kwh: float | None = None
    replan_every: int = 1
    objective: str = 'weighted'
    reserve_terminal_water: bool = False
    runtime_buffer_slots: int = 0

    def __post_init__(self):
        if self.objective not in ('weighted', 'waterwise-strict-approx'):
            raise ValueError('Unknown objective')
        if self.horizon < 1 or self.replan_every < 1 or self.time_limit <= 0:
            raise ValueError("Invalid horizon, interval or time limit")
        if not isinstance(self.runtime_buffer_slots, int) or self.runtime_buffer_slots < 0:
            raise ValueError("runtime_buffer_slots must be a nonnegative integer")
        if self.risk not in ('point', 'joint', 'robust', 'oracle'):
            raise ValueError("Unknown risk mode")
        if self.strategy not in ('milp', 'fcfs', 'edf', 'round-robin', 'cooperative', 'independent', 'streaming-cooperative', 'streaming-independent'):
            raise ValueError("Unknown placement strategy")
        for x in (self.energy_weight, self.water_weight, self.carbon_weight, self.cost_weight, self.grid_weight, self.delay_weight):
            if not np.isfinite(x) or x < 0:
                raise ValueError("Objective weights must be finite/nonnegative")
        for x in (self.water_target_l, self.max_site_it_kwh):
            if x is not None and (not np.isfinite(x) or x < 0):
                raise ValueError("Budgets must be finite/nonnegative")

