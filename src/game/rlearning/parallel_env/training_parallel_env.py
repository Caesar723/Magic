import sys
if __name__=="__main__":

    from pathlib import Path
    src_root = next(parent for parent in Path(__file__).resolve().parents if parent.name == "src")
    if str(src_root) not in sys.path:
        sys.path.append(str(src_root))
    
from typing import TYPE_CHECKING
import random
from queue import Empty
import math
from initinal_file import ORGPATH
import game.rlearning.utils.log as log
from game.rlearning.utils.common import CHECKPOINT_ROOT_PATH
from game.rlearning.utils.model import get_class_by_name
from game.rlearning.utils.file import read_yaml
from game.rlearning.utils.baseParallelEnv import BaseParallelEnv
from game.rlearning.utils.agentSchedule import AgentSchedule
from game.rlearning.evaluations.scheduler import EvaluationScheduler
from game.rlearning.inference.protocol import PolicyUpdate, OpponentStrengthUpdate
if TYPE_CHECKING:
    from game.rlearning.communicate.training_parallel_room import Info_Communication


class Parallel_Env(BaseParallelEnv):
    

    def initinal_config(self, config):
        super().initinal_config(config)

        config_path_list = [f"{ORGPATH}/{path}" for path in config["opponent_config"]]
        self.config_list = {path: read_yaml(path) for path in config_path_list}

        settings = config.get("inference", {}).get("opponent_registration") or {}
        self.schedule_config = settings.get("scheduler", {
            "class_name": "game.rlearning.utils.agentSchedule.AgentSchedule"
        })
        scheduler_class = get_class_by_name(self.schedule_config["class_name"])
        self.opponent_scheduler = scheduler_class(self.schedule_config)

        self.strength_config = settings.get("strength", {})
        self.current_strength = float(self.strength_config.get("initial", 0.5))
        self.strength_alpha = float(self.strength_config.get("smoothing_alpha", 0.2))
        self.last_strength_step = -1


    def run(self):
        """Collect trajectories, update the policy and coordinate evaluations.

        Side effects:
            Updates model weights, publishes checkpoints and records evaluation results.
        """
        register_version = getattr(self.agent1.dataset, "register_policy_version", None)

        if register_version is not None:
            register_version(self.agent1.step)

        while True:
            self.check_workers()

            # Collect evaluation results even when the training queue is empty.
            report = self.evaluation_scheduler.poll()
            if report is not None:
                self.log_evaluation(report)
                self.update_opponent_strength(report)

            # Receive the next trajectory.
            try:
                data = self.info_communication.get_game_data(timeout=1.0)
            except Empty:
                continue

            self.agent1.store_round_data(data)

            # Publish the completed policy update before scheduling evaluations.
            if self.agent1.update():
                step = self.agent1.step

                if register_version is not None:
                    register_version(step)

                self.info_communication.update_model(step, step)

                if self.inference_communication is not None:
                    message = PolicyUpdate(
                        policy_id="main", config_path=self.config_path, restore_step=step
                    )
                    self.inference_communication.control_queue.put(message)

                self.evaluation_scheduler.schedule(step)

            # Keep the original opponent assignment for legacy configurations.
            registration = self.env_config.get("inference", {}).get("opponent_registration")

            if registration is None:
                for worker_id in range(self.num_worker):
                    if not self.info_communication.check_model_update(worker_id):
                        agent_path, config = random.choice(list(self.config_list.items()))
                        logdir = f"{CHECKPOINT_ROOT_PATH}/{config['log_dir']}"

                        restore_step = self.opponent_scheduler.get_restore_step(
                            logdir, self.current_strength
                        )
                        self.info_communication.update_model_opponent(
                            worker_id, agent_path, restore_step
                        )

            if self.agent1.step >= self.agent1.total_step:
                self.stop_inference_server()
                return

    def log_evaluation(self, report: dict):
        """Record evaluation scores and league promotion metrics.

        Args:
            report: Completed evaluation report with its name and checkpoint step.
        Side effects:
            Writes named metrics and preserves existing benchmark score tags.
        """
        step = report["step"]
        name = report["name"]
        benchmark_id = report["benchmark_id"]
        prefix = f"evaluation/{name}"

        # Preserve existing score history alongside readable evaluation names.
        if report["score"] is not None:
            log.sw_scalar(f"{prefix}/score", report["score"], step)
            log.sw_scalar(f"evaluation/{benchmark_id}/score", report["score"], step)

        # Report incomplete games separately from the evaluation score.
        log.sw_scalar(f"{prefix}/valid", int(report["valid"]), step)

        for key in ("games", "completed", "truncated", "errors"):
            log.sw_scalar(f"{prefix}/{key}", report[key], step)

        # Only league evaluations contain promotion results.
        league = report.get("league")
        if league is not None:
            for key in ("challenge_score", "benchmark_score", "reference_score", "valid", "promoted"):
                if league.get(key) is not None:
                    log.sw_scalar(f"league/{key}", float(league[key]), step)

        if log.SW is not None:
            log.SW.flush()

    def start_worker(self):
        """Start training workers and prepare the evaluation schedule.

        Side effects:
            Saves the initial league policy and starts training processes.
        """
        self.evaluation_scheduler = EvaluationScheduler(
            self.env_config, self.evaluation_device, self.agent1.step
        )

        # Save the initial policy before starting league sampling.
        if self.env_config.get("league"):
            import torch
            from pathlib import Path

            folder = Path(self.agent1.logdir) / "league"
            folder.mkdir(parents=True, exist_ok=True)

            weights = {name: model.state_dict() for name, model in self.agent1.models_test.items()}
            torch.save({"step": self.agent1.step, "models": weights}, folder / "initial_policy.pt")
            self.info_communication.update_model(self.agent1.step, self.agent1.step)

        super().start_worker()

    def shutdown(self):
        """Stop evaluation and training processes.

        Side effects:
            Releases evaluation resources before shutting down training workers.
        """
        try:
            scheduler = getattr(self, "evaluation_scheduler", None)
            if scheduler is not None:
                scheduler.shutdown()
        finally:
            super().shutdown()


    def update_opponent_strength(self, report):
        if not self.strength_config.get("update_from_evaluation", False):
            return
        if report.get("valid") is not True or report.get("score") is None:
            return
        if report.get("benchmark_id") != self.schedule_config["benchmark_id"]:
            return

        evaluated_step = int(report["step"])
        if evaluated_step <= self.last_strength_step:
            return

        score = float(report["score"])
        if not math.isfinite(score) or not 0 <= score <= 100:
            return

        score_min = float(self.schedule_config["score_min"])
        score_max = float(self.schedule_config["score_max"])
        measured_strength = (score - score_min) / (score_max - score_min)
        measured_strength = max(0.0, min(1.0, measured_strength))

        alpha = self.strength_alpha
        self.current_strength = (1.0 - alpha) * self.current_strength + alpha * measured_strength
        self.last_strength_step = evaluated_step

        registration = self.env_config.get("inference", {}).get("opponent_registration")
        if registration is not None and self.inference_communication is not None:
            self.inference_communication.control_queue.put(OpponentStrengthUpdate(
                strength=self.current_strength,
                evaluated_step=evaluated_step,
                benchmark_id=report["benchmark_id"],
            ))

        log.sw_scalar("opponent/current_strength", self.current_strength, evaluated_step)
