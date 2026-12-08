import queue
import signal
import time
import traceback
from copy import deepcopy
import torch
import random
import math
import json
from pathlib import Path
from typing import Optional


from game.rlearning.inference.protocol import ReserveOpponent, ReleaseOpponent, OpponentReady, RestoreStep, OpponentMatch
from game.rlearning.net.state_space.jina_text_encoder import JinaTextEncoder
from initinal_file import ORGPATH
from game.rlearning.utils.common import CHECKPOINT_ROOT_PATH
from game.rlearning.utils.agentSchedule import AgentSchedule
from game.rlearning.inference.protocol import InferenceResponse, PolicyUpdate, OpponentStrengthUpdate
from game.rlearning.utils.file import read_yaml
from game.rlearning.utils.model import get_class_by_name


class BatchedInferenceServer:
    """Owns policy models and batches rollout requests on one CUDA device."""

    def __init__(self,communication,config:dict):
        self.communication=communication
        self.model_batch_size = int(config.get("model_batch_size", 32))
        self.device_index = config.get("device_index", 0)
        self.max_batch_size=config.get("max_batch_size",32)
        self.max_wait_seconds=config.get("max_wait_ms",5)/1000
        self.policies={}
        self.running=True
        self.text_encoders={}

    @staticmethod
    def _fatal_cuda_error(error):
        message = str(error).lower()
        markers = ("unspecified launch failure", "illegal memory access", "device-side assert", "context is destroyed", "cuda error: unknown error", "cuda failure 719", "cuda failure 700", "cuda failure 710")
        return any(marker in message for marker in markers)

    def _load_policy(self, config_path, restore_step, force=False, policy_key=None):
        try:
            step = int(restore_step)
        except (TypeError, ValueError):
            step = restore_step

        version = str(step)
        key = config_path if policy_key is None else policy_key
        current = self.policies.get(key)

        if current is None:
            config = deepcopy(read_yaml(config_path))
            config.setdefault("runtime", {})["device_index"] = self.device_index
            trainer_class = get_class_by_name(config["trainer"])

            trainer = trainer_class(
                config, 0, name="inference:shared"
            )
            trainer.pbar=None
            self._share_text_encoder(trainer)
            trainer.dataset.inference_packer=getattr(self.communication,"state_packer",None)

            initial_weights = {
                name: deepcopy({
                    key: value.detach().cpu()
                    if torch.is_tensor(value) else value
                    for key, value in model.state_dict().items()
                })
                for name, model in trainer._models.items()
            }

            current = {
                "trainer": trainer,
                "restore_step": None,
                "initial_weights": initial_weights,
            }
            self.policies[key] = current

        trainer = current["trainer"]

        if not force and current["restore_step"] == version:
            return trainer

        if hasattr(trainer,"clear_policy_graphs"):
            trainer.clear_policy_graphs()

        current["restore_step"] = None

        if step == 0:
            for name, state in current["initial_weights"].items():
                model = trainer._models[name]
                model.load_state_dict(state, strict=False)

                evaluation_model = trainer.models_test[name]
                if evaluation_model is not model:
                    evaluation_model.load_state_dict(
                        state, strict=False
                    )

            trainer.step = 0
            trainer.epoch = 0
        else:
            trainer.restore_checkpoint(step)

        current["restore_step"] = version
        return trainer

    def _share_text_encoder(self,trainer):
        encoder=trainer.models.get("TextEncoder")
        if type(encoder) is not JinaTextEncoder:
            return

        config=trainer.config["model"]["TextEncoder"]
        key = (str(trainer.device), json.dumps(config, sort_keys=True))
        shared=self.text_encoders.setdefault(key,encoder)
        for models in (trainer.models,trainer._models,trainer.models_test):
            models["TextEncoder"]=shared

    def _apply_controls(self):
        while True:
            try:
                command = self.communication.control_queue.get_nowait()
            except queue.Empty:
                return
            if command == "stop":
                self.running = False
                return
            if isinstance(command, PolicyUpdate):
                self._load_policy(command.config_path, command.restore_step, force=True)

    @torch.no_grad()
    def _infer_group(self,requests):
        first=requests[0]
        trainer=self._load_policy(first.config_path,first.restore_step)
        trainer.deterministic_actions = getattr(self, "deterministic_actions", False) or first.policy_id == "pve"
        states=[request.state for request in requests]
        results=trainer.inference(states,isTrain=False)
        return results,first.restore_step


    def _respond_error(self,request,error):
        response=InferenceResponse(
            request_id=request.request_id,
            result={},
            policy_version=request.restore_step,
            error=error
        )
        self.communication.response_queues[request.worker_id].put(response)

    def run(self):
        while self.running:
            self._apply_controls()
            if not self.running:
                break
            try:
                first = self.communication.request_queue.get(timeout=0.1)
            except queue.Empty:
                continue

            requests=[first]
            deadline=time.monotonic()+self.max_wait_seconds
            while len(requests)<self.max_batch_size:
                try:
                    requests.append(self.communication.request_queue.get_nowait())
                    continue
                except queue.Empty:
                    pass

                remaining=deadline-time.monotonic()
                if remaining<=0:
                    break

                try:
                    requests.append(self.communication.request_queue.get(timeout=remaining))
                except queue.Empty:
                    break

            groups = {}
            for request in requests:
                key = (
                    request.config_path,
                    None if request.policy_id == "main" else request.restore_step,
                    request.policy_id == "main",
                )
                groups.setdefault(key, []).append(request)
            for group in groups.values():
                try:
                    results,version=self._infer_group(group)

                    if len(results)!=len(group):
                        raise RuntimeError(f"inference returned {len(results)} results for {len(group)} requests")

                    for request,result in zip(group,results):
                        response=InferenceResponse(
                            request_id=request.request_id,
                            result=result,
                            policy_version=version
                        )
                        self.communication.response_queues[request.worker_id].put(response)
                except Exception as exception:
                    error=traceback.format_exc()
                    for request in group:
                        self._respond_error(request,error)
                    if self._fatal_cuda_error(exception):
                        raise
    def infer_policy(self, trainer, requests):
        results = []
        for start in range(0, len(requests), self.model_batch_size):
            states = [item.state for item in requests[start:start + self.model_batch_size]]
            results.extend(trainer.inference(states, isTrain=False))
        return results

class TrainingInferenceServer(BatchedInferenceServer):
    def __init__(self, communication, config):
        super().__init__(communication, config)
        settings = config["opponent_registration"]
        self.games_per_checkpoint = int(settings.get("games_per_checkpoint", 10))
        worker_count = int(config["num_worker"])

        if not config["opponent_config"] or self.games_per_checkpoint <= 0 or worker_count <= 0:
            raise ValueError("Opponent configs and positive game and worker counts are required")

        self.schedule_config = settings.get("scheduler", {
            "class_name": "game.rlearning.utils.agentSchedule.AgentSchedule"
        })
        scheduler_class = get_class_by_name(self.schedule_config["class_name"])
        self.opponent_scheduler = scheduler_class(self.schedule_config)
        self.current_strength = float(settings.get("strength", {}).get("initial", 0.5))
        self.last_strength_step = -1

        if not math.isfinite(self.current_strength) or not 0 <= self.current_strength <= 1:
            raise ValueError("current_strength must be between 0 and 1")

        self.sources = {}
        for path in config["opponent_config"]:
            path = str(Path(ORGPATH) / path)
            agent_config = read_yaml(path)
            self.sources[path] = str(Path(CHECKPOINT_ROOT_PATH) / agent_config["log_dir"])

        slot_count = math.ceil(worker_count / self.games_per_checkpoint)
        self.pool = [
            {"path": None, "step": None, "used": 0, "active": set(), "retry_at": 0.0}
            for _ in range(slot_count)
        ]
        self.rooms = {}
        self.waiting = {}

    def change_checkpoint(self, slot_id):
        item = self.pool[slot_id]
        if item["active"]:
            return False

        paths = list(self.sources)
        random.shuffle(paths)

        for path in paths:
            excluded = {slot["step"] for slot in self.pool if slot["path"] == path}
            step = self.opponent_scheduler.get_restore_step(
                self.sources[path], self.current_strength, excluded_steps=excluded
            )
            if step is None:
                continue

            step = int(step)
            if step < 0:
                raise ValueError("Opponent needs a fixed checkpoint number")

            key = ("opponent", slot_id)

            # Reuse the trainer only when its config stays the same.
            if item["path"] != path:
                self.policies.pop(key, None)

            self._load_policy(path, step, policy_key=key)
            item.update(path=path, step=step, used=0, retry_at=0.0)
            return True

        item["retry_at"] = time.monotonic() + 30
        return False

    def release_room(self, worker_id):
        self.waiting.pop(worker_id, None)
        slot_id = self.rooms.pop(worker_id, None)
        if slot_id is not None:
            self.pool[slot_id]["active"].remove(worker_id)

    def assign_rooms(self):
        now = time.monotonic()

        for slot_id, item in enumerate(self.pool):
            needs_checkpoint = item["path"] is None or item["used"] >= self.games_per_checkpoint
            if needs_checkpoint and not item["active"] and now >= item["retry_at"]:
                self.change_checkpoint(slot_id)

        for worker_id in list(self.waiting):
            available = [
                index for index, item in enumerate(self.pool)
                if item["path"] is not None and item["used"] < self.games_per_checkpoint
            ]
            if not available:
                return

            slot_id = available[0]
            item = self.pool[slot_id]
            item["used"] += 1
            item["active"].add(worker_id)
            self.rooms[worker_id] = slot_id
            del self.waiting[worker_id]

            self.communication.response_queues[worker_id].put({
                "config_path": item["path"],
                "restore_step": item["step"],
            })

    @torch.no_grad()
    def _infer_group(self, requests):
        first = requests[0]

        if first.policy_id == "main":
            if first.config_path not in self.policies:
                self._load_policy(first.config_path, first.restore_step)
            trainer = self.policies[first.config_path]["trainer"]
            results = trainer.inference([request.state for request in requests], isTrain=False)
            return results, trainer.step

        slot_id = self.rooms.get(first.worker_id)
        if slot_id is None:
            raise RuntimeError("Opponent has no matching registration")

        item = self.pool[slot_id]
        for request in requests:
            registered = self.rooms.get(request.worker_id) == slot_id
            matching = (request.config_path, str(request.restore_step)) == (item["path"], str(item["step"]))
            if not registered or not matching:
                raise RuntimeError("Opponent request does not match its registration")

        trainer = self.policies[("opponent", slot_id)]["trainer"]
        results = trainer.inference([request.state for request in requests], isTrain=False)
        return results, item["step"]
    

    

    

    def _apply_controls(self):
        while True:
            try:
                command = self.communication.control_queue.get_nowait()
            except queue.Empty:
                break

            if command == "stop":
                self.running = False
                return

            if isinstance(command, PolicyUpdate):
                self._load_policy(command.config_path, command.restore_step)

            elif isinstance(command, OpponentStrengthUpdate):
                expected_benchmark = self.schedule_config.get("benchmark_id")
                if expected_benchmark is not None and command.benchmark_id != expected_benchmark:
                    continue
                if command.evaluated_step <= self.last_strength_step:
                    continue

                strength = float(command.strength)
                if not math.isfinite(strength) or not 0 <= strength <= 1:
                    raise ValueError("收到的 current_strength 必须位于 [0, 1]")

                self.current_strength = strength
                self.last_strength_step = command.evaluated_step

            elif isinstance(command, tuple) and command[0] in ("opponent", "release"):
                action, worker_id = command
                self.release_room(worker_id)
                if action == "opponent":
                    self.waiting[worker_id] = None

            else:
                raise TypeError(f"Unknown control command: {command}")

        self.assign_rooms()


class LeagueMainInferenceServer(BatchedInferenceServer):
    def __init__(self, communication, config):
        super().__init__(communication, config)
        self.opponent_services = len(communication.request_queues) - 1
        if self.opponent_services < 1:
            raise ValueError("LeagueMainInferenceServer needs a separate opponent service")

        self.main_config = config["agent_config"]
        scheduler_config = config["opponent_registration"]["scheduler"]
        self.schedule = get_class_by_name(scheduler_config["class_name"])(scheduler_config)
        self.schedule.bind(self.main_config, config["league"])
        self.route_rng = random.Random(scheduler_config.get("seed"))
        self.rooms: dict[int, OpponentMatch] = {}
        self.next_match_id = 0

        self.main = self._load_policy(self.main_config, 0)
        initial = torch.load(
            self.schedule.league.folder / "initial_policy.pt",
            map_location="cpu",
            weights_only=True,
        )
        for models in (self.main._models, self.main.models_test):
            for name, weights in initial["models"].items():
                models[name].load_state_dict(weights)

        self.main.step = int(initial["step"])
        self.policies[self.main_config]["restore_step"] = str(self.main.step)
        self.schedule.publish(self.main.step)

    def route_opponent(self, opponent):
        if opponent["kind"] == "current":
            return 0

        selected = self.schedule.identity({
            "config_path": opponent["config_path"],
            "step": opponent["restore_step"],
        })
        weights = self.schedule.opponent_weights
        before = 0.0

        for key, weight in weights.items():
            if key == selected:
                point = before + self.route_rng.random() * weight
                index = min(
                    self.opponent_services - 1,
                    int(point / sum(weights.values()) * self.opponent_services),
                )
                return index + 1
            before += weight

        raise RuntimeError("Selected opponent is missing from the sampling distribution")

    def request_room(self, worker_id: int):
        if worker_id in self.rooms:
            return

        opponent = self.schedule.select()
        preferred = self.route_opponent(opponent)
        services = [preferred]
        if preferred != 0:
            available_services = range(1, self.opponent_services + 1)
            services.extend(service for service in available_services if service != preferred)

        self.next_match_id += 1
        self.rooms[worker_id] = OpponentMatch(self.next_match_id, opponent, services)

    def assign_rooms(self):
        now = time.monotonic()
        for worker_id, match in self.rooms.items():
            if match.ready or match.service is not None or now < match.retry_at:
                continue

            match.service = match.services[match.service_index]
            match.service_index = (match.service_index + 1) % len(match.services)
            if match.service == 0:
                self.start_room(worker_id, match)
                continue

            request = ReserveOpponent(worker_id, match.match_id, match.opponent)
            self.communication.control_queues[match.service].put(request)

    def when_opponent_ready(self, reply: OpponentReady):
        match = self.rooms.get(reply.worker_id)
        same_match = match is not None and match.match_id == reply.match_id

        if not same_match or match.service != reply.service:
            # A cancelled request may receive a late confirmation; release its reservation.
            if reply.accepted:
                release = ReleaseOpponent(reply.worker_id, reply.match_id)
                self.communication.control_queues[reply.service].put(release)
            return

        if match.ready:
            return
        if reply.accepted:
            self.start_room(reply.worker_id, match)
            return

        match.service = None
        if match.service_index == 0:
            match.retry_at = time.monotonic() + 0.5

    def start_room(self, worker_id: int, match: OpponentMatch):
        match.ready = True
        self.communication.routes[worker_id] = match.service
        self.communication.response_queues[worker_id].put(match.opponent)

    def finish_room(self, worker_id: int, score: Optional[float] = None):
        match = self.rooms.pop(worker_id, None)
        if match is None:
            return

        if match.service:
            release = ReleaseOpponent(worker_id, match.match_id)
            self.communication.control_queues[match.service].put(release)
        if score is not None:
            self.schedule.record_result(match.opponent, score)

    def _apply_controls(self):
        while True:
            try:
                command = self.communication.control_queue.get_nowait()
            except queue.Empty:
                break

            if command == "stop":
                self.schedule.save()
                self.running = False
                return
            if isinstance(command, PolicyUpdate):
                self.main = self._load_policy(self.main_config, command.restore_step)
                self.schedule.publish(self.main.step)
                continue
            if isinstance(command, OpponentReady):
                self.when_opponent_ready(command)
                continue

            action, worker_id, *values = command
            if action == "opponent":
                self.request_room(worker_id)
            elif action == "release":
                self.finish_room(worker_id)
            elif action == "result":
                self.finish_room(worker_id, values[0])

        self.assign_rooms()

    @torch.no_grad()
    def _infer_group(self, requests):
        if any(item.policy_id != "main" for item in requests):
            raise RuntimeError("The Main service received a frozen-opponent request")

        self.main.deterministic_actions = False
        return self.infer_policy(self.main, requests), self.main.step


class LeagueOpponentInferenceServer(BatchedInferenceServer):
    def __init__(self, communication, config):
        super().__init__(communication, config)
        self.cache_size = int(config["opponent_registration"].get("max_cached_opponents", 10))
        if self.cache_size < 1:
            raise ValueError("max_cached_opponents must be positive")
        self.games: dict[tuple[int, int], tuple[str, str, int]] = {}

    @staticmethod
    def policy_key(path: str, step: RestoreStep) -> tuple[str, str, int]:
        return "opponent", path, int(step)

    def reserve_opponent(self, request: ReserveOpponent):
        opponent = request.opponent
        key = self.policy_key(opponent["config_path"], opponent["restore_step"])
        reply = OpponentReady(request.worker_id, request.match_id, self.communication.service_id)

        if key not in self.policies and len(self.policies) >= self.cache_size:
            active_models = set(self.games.values())
            idle_models = [model for model in self.policies if model not in active_models]
            if not idle_models:
                self.communication.control_queues[0].put(reply)
                return
            del self.policies[idle_models[0]]

        self._load_policy(key[1], key[2], policy_key=key)
        self.games[(request.worker_id, request.match_id)] = key  # Load and reserve the model before allowing the worker to start.
        reply.accepted = True
        self.communication.control_queues[0].put(reply)

    def _apply_controls(self):
        while self.running:
            try:
                command = self.communication.control_queue.get_nowait()
            except queue.Empty:
                return

            if command == "stop":
                self.running = False
            elif isinstance(command, ReserveOpponent):
                self.reserve_opponent(command)
            elif isinstance(command, ReleaseOpponent):
                self.games.pop((command.worker_id, command.match_id), None)

    @torch.no_grad()
    def _infer_group(self, requests):
        if any(request.policy_id == "main" for request in requests):
            raise RuntimeError("An opponent service received a Main request")

        first = requests[0]
        key = self.policy_key(first.config_path, first.restore_step)
        current = self.policies.pop(key)
        self.policies[key] = current
        trainer = current["trainer"]
        trainer.deterministic_actions = False
        return self.infer_policy(trainer, requests), first.restore_step


def inference_server_process(communication, config):
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    torch.set_num_threads(config.get("torch_threads", 1))

    server_class = (
        TrainingInferenceServer
        if config.get("opponent_registration") is not None
        else BatchedInferenceServer
    )
    if config.get("class_name"):
        server_class = get_class_by_name(config["class_name"])

    server = server_class(communication, config)
    server.run()
