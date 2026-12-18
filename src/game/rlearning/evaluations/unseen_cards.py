from game.rlearning.parallel_env.evaluation_parallel_env import Parallel_Env
from game.rlearning.utils.file import read_yaml


class UnseenCardEvaluation(Parallel_Env):
    def build_cases(self, opponent_configs=None, opponent_steps=None, pairs=None) -> list[dict]:
        """Evaluate unseen agent decks against existing opponent decks.

        Args:
            opponent_configs: Optional opponent configs keyed by path.
            opponent_steps: Optional checkpoint lists keyed by opponent path.
            pairs: Optional number of opening pairs per matchup.
        Returns:
            Paired evaluation tasks for each unseen deck.
        """
        catalog = read_yaml(self.source_path(self.evaluation_config["deck_catalog"]))
        templates = super().build_cases(opponent_configs, opponent_steps, pairs)
        cases = []

        # Keep the original opponent decks, seeds and seat assignments.
        for deck in catalog["decks"]:
            deck_id = deck["id"]
            cards = deck["cards"]

            for template in templates:
                cases.append({
                    **template,
                    "match_id": len(cases),
                    "matchup": f"{template['matchup']}|unseen:{deck_id}",
                    "agent_deck": cards,
                })
        return cases