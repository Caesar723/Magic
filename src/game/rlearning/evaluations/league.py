import hashlib
import json
from copy import deepcopy
from pathlib import Path

from initinal_file import ORGPATH
from game.rlearning.utils.common import CHECKPOINT_ROOT_PATH
from game.rlearning.utils.file import read_yaml
from game.rlearning.parallel_env.evaluation_parallel_env import Parallel_Env


class League:
    def __init__(self, main_config, settings):
        config = read_yaml(main_config)
        self.folder = Path(CHECKPOINT_ROOT_PATH) / config["log_dir"] / "league"
        self.path = self.folder / "champions.json"
        self.initial = self.version(settings["initial_champion"])

    @staticmethod
    def version(item):
        path = str((Path(ORGPATH) / item["config_path"]).resolve())
        step = int(item["step"])
        if step <= 0:
            raise ValueError("League checkpoints must use a positive, fixed step")
        return {"config_path": path, "step": step}

    def load(self):
        if self.path.exists():
            return json.loads(self.path.read_text(encoding="utf-8"))
        champion = {**self.initial, "benchmark": None}
        return {"current": champion, "champions": [champion]}

    def save(self, data):
        self.folder.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temporary.replace(self.path)

    def save_benchmark(self, champion, benchmark):
        data = self.load()
        for item in [data["current"], *data["champions"]]:
            if self.version(item) == self.version(champion):
                item["benchmark"] = benchmark
        self.save(data)

    def promote(self, candidate, benchmark):
        data = self.load()
        champion = {**self.version(candidate), "benchmark": benchmark}
        data["current"] = champion
        if not any(self.version(item) == self.version(candidate) for item in data["champions"]):
            data["champions"].append(champion)
        self.save(data)


class LeagueEvaluation(Parallel_Env):
    def __init__(self, config_path, agent_config=None, restore_step=None):
        super().__init__(config_path, agent_config, restore_step)
        self.settings = self.env_config["league"]
        self.league = League(self.config_path, self.settings)
        self.league.save(self.league.load())
        self.promotion = None

        games = int(self.settings.get("champion_games", 400))
        if games <= 0 or games % 2:
            raise ValueError("champion_games must be a positive even number")

    def benchmark_key(self, config_path):
        value = json.dumps(read_yaml(config_path), sort_keys=True).encode()
        return self.benchmark_id + ":" + hashlib.sha256(value).hexdigest()[:16]

    def start_evaluation(self, restore_step):
        if self.active is not None:
            raise RuntimeError("The previous league evaluation is still running")

        candidate = {
            "config_path": self.config_path,
            "step": self.checkpoint_step(self.config_path, restore_step),
        }
        champion = deepcopy(self.league.load()["current"])
        champion_config = read_yaml(champion["config_path"])
        reference_key = self.benchmark_key(champion["config_path"])

        reference = champion.get("benchmark")
        if reference is not None and reference["key"] != reference_key:
            reference = None

        challenge_cases = self.build_cases(
            opponent_configs={champion["config_path"]: champion_config},
            opponent_steps={champion["config_path"]: [champion["step"]]},
            pairs=int(self.settings.get("champion_games", 400)) // 2,
        )

        jobs = []
        if reference is None:
            jobs.append(("reference", champion, self.cases, self.benchmark_id + "-reference"))
        jobs.append(("benchmark", candidate, self.cases, self.benchmark_id))
        jobs.append(("challenge", candidate, challenge_cases, self.benchmark_id + "-challenge"))

        self.promotion = {
            "candidate": candidate,
            "champion": champion,
            "key": reference_key,
            "reference": reference,
            "jobs": jobs,
            "reports": {},
        }
        self._start_next()
        return self.active["id"]

    def _start_next(self):
        role, model, cases, benchmark_id = self.promotion["jobs"].pop(0)
        self.promotion["role"] = role
        super().start_evaluation(
            model["step"],
            agent_config=model["config_path"],
            cases=cases,
            benchmark_id=benchmark_id,
        )

    def poll_evaluation(self):
        report = super().poll_evaluation()
        if report is None:
            return None

        state = self.promotion
        state["reports"][state["role"]] = report
        if state["jobs"]:
            self._start_next()
            return None

        reference = state["reference"]
        reference_report = state["reports"].get("reference")
        if reference_report is not None and reference_report["valid"]:
            reference = {"key": state["key"], "score": reference_report["score"]}
            self.league.save_benchmark(state["champion"], reference)

        benchmark = state["reports"]["benchmark"]
        challenge = state["reports"]["challenge"]
        valid = reference is not None and benchmark["valid"] and challenge["valid"]
        different = state["candidate"] != self.league.version(state["champion"])

        promoted = bool(
            valid
            and different
            and challenge["score"] >= self.settings.get("promotion_score", 55.0)
            and benchmark["score"] >= reference["score"] - self.settings.get("max_benchmark_drop", 3.0)
        )

        if promoted:
            key = self.benchmark_key(state["candidate"]["config_path"])
            self.league.promote(state["candidate"], {"key": key, "score": benchmark["score"]})

        result = dict(benchmark)
        result["league"] = {
            "candidate": state["candidate"],
            "champion": state["champion"],
            "valid": bool(valid),
            "promoted": promoted,
            "challenge_score": challenge["score"],
            "benchmark_score": benchmark["score"],
            "reference_score": reference["score"] if reference else None,
            "reports": {name: item["evaluation_id"] for name, item in state["reports"].items()},
        }

        output = self.league.folder / f"promotion_{benchmark['evaluation_id']}.json"
        output.write_text(json.dumps(result, indent=2), encoding="utf-8")
        self.promotion = None
        return result