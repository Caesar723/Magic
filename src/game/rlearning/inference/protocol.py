from dataclasses import dataclass
from typing import Any, Optional, Union


RestoreStep = Union[int, str]


@dataclass
class InferenceRequest:
    worker_id: int
    request_id: int
    policy_id: str
    config_path: str
    restore_step: RestoreStep
    state: dict[str, Any]


@dataclass
class InferenceResponse:
    request_id:int
    result:dict[str,Any]
    policy_version:RestoreStep
    error:Optional[str]=None


@dataclass
class PolicyUpdate:
    policy_id: str
    config_path: str
    restore_step: RestoreStep

@dataclass
class OpponentStrengthUpdate:
    strength: float
    evaluated_step: int
    benchmark_id: str

@dataclass
class ReserveOpponent:
    worker_id: int
    match_id: int
    opponent: dict[str, Any]


@dataclass
class ReleaseOpponent:
    worker_id: int
    match_id: int


@dataclass
class OpponentReady:
    worker_id: int
    match_id: int
    service: int
    accepted: bool = False


@dataclass
class OpponentMatch:
    match_id: int
    opponent: dict
    services: list[int]
    service: Optional[int] = None
    service_index: int = 0
    ready: bool = False
    retry_at: float = 0.0