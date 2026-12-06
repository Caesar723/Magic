import random
import os
import math
import json
from bisect import bisect_left
from pathlib import Path



class AgentSchedule:
    def __init__(self, config):
        self.items = config.get("items", ["good_model.txt", "great_model.txt"])
        self.probs = config.get("probs", [0.3, 0.7])
        self.rng = random.Random(config.get("seed"))
        self.paths_cache = {}


    def _read_steps(self, path):
        path = Path(path)
        try:
            stat = path.stat()
        except FileNotFoundError:
            return []

        signature = (stat.st_mtime_ns, stat.st_size)
        cached = self.paths_cache.get(path)
        if cached is not None and cached[0] == signature:
            return cached[1]

        steps = []
        for line in path.read_text(encoding="utf-8").splitlines():
            value = line.strip()
            if value.isascii() and value.isdecimal():
                steps.append(int(value))

        self.paths_cache[path] = (signature, steps)
        return steps

    @staticmethod
    def _available_steps(logdir):
        folder = Path(logdir) / "ckpt"
        steps = set()
        if not folder.is_dir():
            return steps

        for path in folder.glob("g_*"):
            value = path.name[2:]
            if not value.isascii() or not value.isdecimal():
                continue

            step = int(value)
            if step > 0 and path.is_file() and (folder / f"i_{step}").is_file():
                steps.add(step)

        return steps

    def get_restore_step(self, logdir, current_strength, excluded_steps=None):
        excluded = set(excluded_steps or ())
        available = self._available_steps(logdir) - excluded
        groups, weights = [], []

        for name, probability in zip(self.items, self.probs):
            if probability <= 0:
                continue

            steps = self._read_steps(Path(logdir) / name)
            candidates = [step for step in steps if step not in excluded and (step == 0 or step in available)]
            if candidates:
                groups.append(candidates)
                weights.append(probability)

        if groups:
            candidates = self.rng.choices(groups, weights=weights, k=1)[0]
            return self.rng.choice(candidates)

        if available:
            return self.rng.choice(sorted(available))

        return None if 0 in excluded else 0



class BenchmarkGaussianSchedule(AgentSchedule):
    def __init__(self, config):
        self.candidate_list = config.get("candidate_list", "great_model.txt")
        super().__init__({
            "items": [self.candidate_list],
            "probs": [1.0],
            "seed": config.get("seed"),
        })

        self.benchmark_id = config["benchmark_id"]
        self.evaluation_dir = config.get("evaluation_dir", "evaluation")
        self.score_min = float(config["score_min"])
        self.score_max = float(config["score_max"])
        self.strength_offset = float(config.get("strength_offset", 0.0))
        self.sigma = float(config.get("sigma", 5.0))
        self.bin_width = float(config.get("bin_width", 2.0))
        self.report_cache = {}

        values = [self.score_min, self.score_max, self.strength_offset, self.sigma, self.bin_width]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("分布参数必须是有限数值")
        if self.score_max <= self.score_min:
            raise ValueError("score_max 必须大于 score_min")
        if self.sigma <= 0 or self.bin_width <= 0:
            raise ValueError("sigma 和 bin_width 必须大于零")

    def _load_report_scores(self, logdir):
        folder = Path(logdir) / self.evaluation_dir
        files, signature = [], []

        for path in sorted(folder.glob("*.json")):
            try:
                stat = path.stat()
            except FileNotFoundError:
                continue

            files.append(path)
            signature.append((path.name, stat.st_mtime_ns, stat.st_size))

        signature = tuple(signature)
        cached = self.report_cache.get(folder)
        if cached is not None and cached[0] == signature:
            return cached[1]

        collected = {}
        for path in files:
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (FileNotFoundError, json.JSONDecodeError):
                continue

            report = data.get("report", {})
            if report.get("benchmark_id") != self.benchmark_id:
                continue
            if report.get("valid") is not True or report.get("score") is None:
                continue

            try:
                step = int(report["step"])
                score = float(report["score"])
            except (KeyError, TypeError, ValueError):
                continue

            if step > 0 and math.isfinite(score) and 0 <= score <= 100:
                collected.setdefault(step, []).append(score)

        scores = {step: sum(values) / len(values) for step, values in collected.items()}
        self.report_cache[folder] = (signature, scores)
        return scores

    def _candidate_bins(self, logdir, candidates):
        scores = self._load_report_scores(logdir)
        evaluated = sorted(scores)
        bins = {}
        if not evaluated:
            return bins

        for step in candidates:
            if step in scores:
                score = scores[step]
            else:
                index = bisect_left(evaluated, step)
                if index == 0 or index == len(evaluated):
                    continue
                left, right = evaluated[index - 1], evaluated[index]
                fraction = (step - left) / (right - left)
                score = scores[left] + fraction * (scores[right] - scores[left])

            bin_id = math.floor(score / self.bin_width)
            bins.setdefault(bin_id, []).append(step)
        return bins

    def get_restore_step(self, logdir, current_strength, excluded_steps=None):
        excluded = set(excluded_steps or ())
        strength = float(current_strength)
        
        steps = self._read_steps(Path(logdir) / self.candidate_list)
        if not steps:
            return None

        candidates = sorted((set(steps) & self._available_steps(logdir)) - excluded)
        if not candidates:
            return None

        bins = self._candidate_bins(logdir, candidates)
        if not bins:
            return self.rng.choice(candidates)

        position = max(0.0, min(1.0, strength + self.strength_offset))
        center = self.score_min + position * (self.score_max - self.score_min)
        bin_ids = sorted(bins)
        log_weights = [-0.5 * (((value + 0.5) * self.bin_width - center) / self.sigma) ** 2 for value in bin_ids]
        maximum = max(log_weights)
        weights = [math.exp(value - maximum) for value in log_weights]
        chosen = self.rng.choices(bin_ids, weights=weights, k=1)[0]
        return self.rng.choice(bins[chosen])


class LeagueSchedule(AgentSchedule):
    def __init__(self, config):
        super().__init__(config)
        self.config = config
        self.probabilities = config.get("probabilities", {
            "current": 0.3, "baseline": 0.2, "recent": 0.3, "champions": 0.2,
        })
        self.recent_count = int(config.get("recent_count", 6))
        self.recent_interval = int(config.get("recent_interval", 2000))
        self.alpha = float(config.get("pfsp_alpha", 0.05))
        self.use_pfsp = bool(config.get("pfsp", True))
        self.refresh_at = 0.0
        self.save_at = 0.0

        names = {"current", "baseline", "recent", "champions"}
        valid = set(self.probabilities) <= names
        valid = valid and all(math.isfinite(p) and p >= 0 for p in self.probabilities.values())
        valid = valid and sum(self.probabilities.get(name, 0) for name in names - {"recent"}) > 0
        if not valid or self.recent_count < 1 or self.recent_interval < 1 or not 0 < self.alpha <= 1:
            raise ValueError("Invalid LeagueSchedule probabilities, history size, interval, or alpha")

    def bind(self, main_config, league_settings):
        from game.rlearning.evaluations.league import League
        from game.rlearning.utils.common import CHECKPOINT_ROOT_PATH
        from game.rlearning.utils.file import read_yaml

        self.main_config = str(Path(main_config).resolve())
        self.main_logdir = str(Path(CHECKPOINT_ROOT_PATH) / read_yaml(main_config)["log_dir"])
        self.league = League(main_config, league_settings)
        self.baseline = self.league.version(self.config.get("baseline", league_settings["initial_champion"]))
        self.path = self.league.folder / "sampling.json"

        saved = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.recent = saved.get("recent", [])
        self.win_rates = saved.get("win_rates", {})
        self.champions = []
        self.step = 0

    def publish(self, step):
        self.step = int(step)
        available = self._available_steps(self.main_logdir)
        self.recent = [value for value in self.recent if value <= self.step and value in available]

        last = self.recent[-1] if self.recent else -self.recent_interval
        if self.step in available and self.step - last >= self.recent_interval:
            self.recent.append(self.step)

        self.recent = self.recent[-self.recent_count:]
        self.save()

    @staticmethod
    def identity(item):
        return f"{item['config_path']}|{item['step']}"

    def select(self):
        import time

        if time.monotonic() >= self.refresh_at:
            self.champions = [self.league.version(item) for item in self.league.load()["champions"]]
            self.refresh_at = time.monotonic() + 5

        pools = {
            "current": [{"config_path": self.main_config, "step": self.step}],
            "baseline": [self.baseline],
            "recent": [{"config_path": self.main_config, "step": step} for step in self.recent],
            "champions": self.champions,
        }
        groups = [name for name, values in pools.items() if values and self.probabilities.get(name, 0) > 0]
        weights = [self.probabilities[name] for name in groups]

        self.opponent_weights = {}
        pool_weights = {}

        for name in groups:
            values = pools[name]
            item_weights = [1.0] * len(values)
            if self.use_pfsp and name in {"recent", "champions"}:
                item_weights = [
                    (1 - self.win_rates.get(self.identity(item), 0.5)) ** 2 + 0.05
                    for item in values
                ]
            pool_weights[name] = item_weights

            if name != "current":
                for item, weight in zip(values, item_weights):
                    key = self.identity(item)
                    mass = self.probabilities[name] * weight / sum(item_weights)
                    self.opponent_weights[key] = self.opponent_weights.get(key, 0) + mass

        group = self.rng.choices(groups, weights=weights, k=1)[0]
        item = self.rng.choices(pools[group], weights=pool_weights[group], k=1)[0]

        return {
            "kind": "current" if group == "current" else "checkpoint",
            "source": group,
            "config_path": item["config_path"],
            "restore_step": item["step"],
        }

    def record_result(self, opponent, score):
        import time

        if opponent["kind"] == "current":
            return

        key = self.identity({
            "config_path": opponent["config_path"],
            "step": opponent["restore_step"],
        })
        previous = self.win_rates.get(key, 0.5)
        self.win_rates[key] = (1 - self.alpha) * previous + self.alpha * score

        if time.monotonic() >= self.save_at:
            self.save()
            self.save_at = time.monotonic() + 30

    def save(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary = self.path.with_suffix(".tmp")
        data = {"recent": self.recent, "win_rates": self.win_rates}
        temporary.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temporary.replace(self.path)