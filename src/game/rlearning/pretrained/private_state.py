from game.rlearning.pretrained.entity_transition_graph import EntityTransitionGraphFeatures
from game.rlearning.utils.cuda_graph import CudaGraphRunner
from game.rlearning.utils.tensor_bucket_layout import TensorBucketLayout


class PrivateStateFeatures(EntityTransitionGraphFeatures):
    """Share frozen Stage 1 card, action and state inference with graph replay."""

    operations = dict(EntityTransitionGraphFeatures.operations,
                      state_embedding=("encode_state", ("state_embeddings",)))

    def __init__(self, models, config):
        """Extend the existing frozen-feature adapter with state graph buckets.

        Args:
            models: Frozen Stage 1 networks loaded by the shared loader.
            config: Original Stage 1 architecture settings.
        """
        super().__init__(models, config)
        names = ("global_state", "entity_card_types", "entity_card_costs", "entity_card_color_identity",
                 "entity_card_special_types", "entity_card_atks", "entity_card_hps",
                 "entity_card_has_state", "entity_card_is_attacker", "entity_card_mask", "stack_player_one_hot")
        self.state_graph = CudaGraphRunner(max_graphs=8, capture_after=3)
        self.state_layout = TensorBucketLayout(
            buckets={"state": (8, 32, 64, 128)},
            input_axes={name: {0: "state"} for name in names},
            output_axes={"state_embeddings": {0: "state"}}
        )

    def encode_state(self, **inputs):
        """Encode player views using the same pretrained state network.

        Args:
            inputs: Flattened Stage 1 global, entity and stack tensors.
        Returns:
            Frozen state summary vectors.
        """
        state = self.build_state(**inputs)
        embedding, _, _, _ = self.models["StateTransformerEncoder"](state)
        return {"state_embeddings": embedding}

    def _state_forward(self, inputs):
        """Adapt numeric state inputs to the existing graph runner.

        Args:
            inputs: Static or eager Stage 1 state tensors.
        Returns:
            Encoded state summaries.
        """
        return self.encode_state(**inputs)

    def run_inference(self, operation, inputs, candidate_layout=None):
        """Use the existing graph infrastructure for all frozen operations.

        Args:
            operation: Card, action or state embedding operation.
            inputs: Operation-specific tensors.
            candidate_layout: Optional legal-action slot mapping.
        Returns:
            Encoded features with bucket padding removed.
        """
        if operation == "state_embedding":
            return self.state_graph.run(self._state_forward, inputs, self.state_layout)
        return super().run_inference(operation, inputs, candidate_layout)
