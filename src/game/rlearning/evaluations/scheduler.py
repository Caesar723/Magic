from pathlib import Path
from typing import Optional

from initinal_file import ORGPATH
from game.rlearning.utils.file import read_yaml
from game.rlearning.utils.model import get_class_by_name


class EvaluationScheduler:
    def __init__(self, training: dict, device: int, step: int):
        """Load selected evaluations without starting their workers.

        Args:
            training: Training configuration, including the main policy.
            device: GPU index assigned to evaluation.
            step: Initial or restored training step.
        Raises:
            ValueError: The schedule contains invalid names or intervals.
        """
        self.agent_config = training["agent_config"]
        self.configs = {}
        self.intervals = {}
        self.last_step = {}
        self.pending: dict[str, int] = {}
        self.current = None
        self.evaluator = None

        # Keep older training configurations usable.
        entries = training.get("evaluations")
        if entries is None:
            entries = []
            if training.get("evaluation_config"):
                entries.append({
                    "config": training["evaluation_config"],
                    "interval": training.get("evaluation_interval", 10000),
                })

        # Load each evaluation independently.
        for entry in entries:
            path = Path(ORGPATH) / entry["config"]
            config = read_yaml(path)
            name = config.get("name", path.stem)
            interval = entry["interval"]

            if not isinstance(name, str) or not name.strip() or name in self.configs:
                raise ValueError(f"Invalid or duplicate evaluation name: {name}")
            if type(interval) is not int or interval <= 0:
                raise ValueError(f"Invalid evaluation interval for {name}: {interval}")

            # Use the evaluation device assigned by the training environment.
            config.setdefault("runtime", {})["inference_services"] = {
                "evaluation": {"device": device}
            }

            if training.get("league"):
                config["league"] = training["league"]

            self.configs[name] = config
            self.intervals[name] = interval
            self.last_step[name] = step

    def schedule(self, step: int):
        """Queue due evaluations for a saved checkpoint.

        Args:
            step: Step of the completed checkpoint.
        Side effects:
            Keeps only the latest due step per waiting evaluation.
        """
        for name, interval in self.intervals.items():
            if step - self.last_step[name] >= interval:
                self.pending[name] = step
                self.last_step[name] = step

    def poll(self) -> Optional[dict]:
        """Collect one report or start the next queued evaluation.

        Returns:
            A named report when ready, otherwise None.
        Side effects:
            Reuses workers for the same evaluator and replaces them on a switch.
        """
        # Let the active evaluator finish its own internal stages.
        if self.evaluator is not None and self.evaluator.active is not None:
            report = self.evaluator.poll_evaluation()

            if report is not None:
                report["name"] = self.current

            return report

        if not self.pending:
            return None

        # Start the oldest waiting evaluation.
        name = next(iter(self.pending))

        if name != self.current:
            self.shutdown()

            config = self.configs[name]
            evaluator_class = get_class_by_name(config["env"])
            self.evaluator = evaluator_class(config, agent_config=self.agent_config)
            self.evaluator.start_worker()
            self.current = name

        # Use the scheduled checkpoint even if training has moved forward.
        self.evaluator.start_evaluation(self.pending[name])
        del self.pending[name]
        return None

    def shutdown(self):
        """Release the current evaluation workers and inference process.

        Side effects:
            Clears the resident evaluator while preserving queued work.
        """
        if self.evaluator is not None and self.evaluator.manager is not None:
            self.evaluator.shutdown()

        self.evaluator = None
        self.current = None