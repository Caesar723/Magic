from pathlib import Path

import torch
import torch.nn.functional as F
import numpy as np

from game.game_function_tool import ORGPATH
from game.rlearning.pretrained.loader import PretrainedLoader
from game.rlearning.utils.baseAgent import BaseTrainer
from game.rlearning.utils.data import batch_to_cuda,detach_cuda,to_cpu
from game.rlearning.utils.cuda_graph import CudaGraphRunner
from game.rlearning.utils.tensor_bucket_layout import TensorBucketLayout
from game.rlearning.utils.cuda_input_buffer import CudaInputBuffer


class CASTER_PPO_Pointer(BaseTrainer):
    policy_modules = ("StateTransformer", "TemporalBlockActor", "TemporalBlockCritic", "Actor", "Critic")

    def __init__(self, config,restore_step, rank=0, n_gpus=1,name="main"):
        super().__init__(config,restore_step, rank, n_gpus,name)

        self.embed_dim=config["model"]["CandidateEncoder"]["embed_dim"]
        self.planner_dim=config["planner_dim"]
        self.q_dim=config["q_dim"]
        self.rl_zone_paths=(
            ("card_zones","hand"),
            ("card_zones","graveyard"),
            ("card_zones","stack_cards"),
            ("board_zones","self_board"),
            ("board_zones","oppo_board"),
            ("board_zones","self_land"),
            ("board_zones","oppo_land")
        )
        self.action_zone_paths=(
            ("card_zones","hand"),
            ("card_zones","library"),
            ("card_zones","graveyard"),
            ("card_zones","stack_cards"),
            ("board_zones","self_board"),
            ("board_zones","oppo_board"),
            ("board_zones","self_land"),
            ("board_zones","oppo_land")
        )
    def _init_extra(self):
        """Select the feature sources for this policy.

        Side effects:
            Loads frozen sessions only when features are outside the PPO model.
        """
        super()._init_extra()
        settings = self.config.get("ablation", {})
        self.use_pretrained = settings.get("use_pretrained", True)
        self.use_planner = settings.get("use_planner", True)
        self.use_prior = settings.get("use_prior", True)
        self.trainable_features = "TransitionFeatures" in self.config["model"]
        if not self.use_pretrained or self.trainable_features:
            self.extra = {"device": self.device}
            return

        device = self.device
        root=Path(ORGPATH).resolve().parent
        pretrained=PretrainedLoader.get(self.config["extra"]["pretrained"],device,root)
        self.extra={
            "device":device,
            "card_embedding":pretrained.session("card_embedding"),
            "action_embedding":pretrained.session("action_embedding")
        }

    def _forward(self,batch,models,isTrain,step,epoch):
        batch=self.predict(batch,models,isTrain,step,epoch)
        mask=batch["valid_mask"].bool() & batch["time_mask"]
        loss={}

        value=batch["value"][mask]
        value_target=batch["value_target"][mask].detach()
        new_prob_log=batch["new_prob_log"][mask]
        old_prob_log=batch["old_prob_log"][mask].detach()
        advantage=batch["advantage"][mask].detach()
        entropy=batch["entropy"][mask]
        total_loss=value.new_zeros(())

        if self.config.get("w_val_loss",0)>0:
            val_loss=F.mse_loss(value,value_target)
            total_loss+=self.config["w_val_loss"]*val_loss
            loss["val_loss"]=val_loss

        log_ratio=new_prob_log-old_prob_log
        ratio=torch.exp(log_ratio)

        if self.config.get("w_act_loss",0)>0:
            surr1=ratio*advantage
            surr2=torch.clamp(ratio,1-self.config["ppo"]["clip_para"],1+self.config["ppo"]["clip_para"])*advantage
            act_loss=-torch.min(surr1,surr2).mean()
            total_loss+=self.config["w_act_loss"]*act_loss
            loss["act_loss"]=act_loss

        if self.config.get("w_kl_loss",0)>0:
            kl_loss=((ratio-1)-log_ratio).mean()
            total_loss+=self.config["w_kl_loss"]*kl_loss
            loss["kl_loss"]=kl_loss

        if self.config.get("w_entropy_loss",0)>0:
            entropy_loss=-entropy.mean()
            total_loss+=self.config["w_entropy_loss"]*entropy_loss
            loss["entropy_loss"]=entropy_loss

        loss["total_loss"]=total_loss
        return loss


    @staticmethod
    def _select_time(x,flat_time_mask):
        if flat_time_mask is None:
            return x[:,0]
        return x.flatten(0,1)[flat_time_mask]

    @staticmethod
    def _restore_time(x,valid_indices,batch_size,time_steps):
        if valid_indices is None:
            return x.unsqueeze(1)
        flat=x.new_zeros((batch_size*time_steps,)+x.shape[1:])
        flat=flat.index_copy(0,valid_indices,x)
        return flat.view(batch_size,time_steps,*x.shape[1:])

    @staticmethod
    def _build_time_layout(lengths,time_steps,device,single_step=False):
        lengths=lengths.to(device=device,dtype=torch.long)
        if single_step and time_steps==1:
            time_mask=torch.ones((lengths.shape[0],1),dtype=torch.bool,device=device)
            return lengths,time_mask,None,None

        time_mask=torch.arange(time_steps,device=device).unsqueeze(0)<lengths.unsqueeze(1)
        flat_time_mask=time_mask.reshape(-1)
        valid_indices=flat_time_mask.nonzero(as_tuple=False).squeeze(-1)
        return lengths,time_mask,flat_time_mask,valid_indices

    @staticmethod
    def _concat_zone_field(state,zone_paths,field):
        return torch.cat([state[group][zone][field] for group,zone in zone_paths],dim=2)

    def _select_zone_field(self,state,zone_paths,field,flat_time_mask):
        return self._select_time(self._concat_zone_field(state,zone_paths,field),flat_time_mask)

    def _flatten_zone_descriptions(self,state,zone_paths,valid_indices,time_steps):
        descriptions=[]
        if valid_indices is None:
            group,zone=zone_paths[0]
            indices=range(len(state[group][zone]["descriptions"]))
        else:
            indices=valid_indices.detach().cpu().tolist()

        for flat_index in indices:
            batch_index=flat_index//time_steps
            time_index=flat_index%time_steps
            for group,zone in zone_paths:
                descriptions.extend(state[group][zone]["descriptions"][batch_index][time_index])
        return descriptions

    @staticmethod
    def _flatten_candidate_descriptions(candidates,valid_indices,time_steps):
        descriptions=[]
        if valid_indices is None:
            indices=range(len(candidates["descriptions"]))
        else:
            indices=valid_indices.detach().cpu().tolist()

        for flat_index in indices:
            batch_index=flat_index//time_steps
            time_index=flat_index%time_steps
            descriptions.extend(candidates["descriptions"][batch_index][time_index])
        return descriptions

    def _encode_cards(self, inputs: dict, models: dict, use_graph: bool) -> torch.Tensor:
        """Encode occupied cards for either packed inference or PPO.

        Args:
            inputs: Text and structured features of occupied cards.
            models: Networks for the active policy.
            use_graph: Allow graph replay for frozen features.
        Returns:
            One embedding per occupied card.
        """
        # Registered feature networks participate in optimizers and checkpoints.
        if self.trainable_features:
            return models["TransitionFeatures"]("card_embedding", inputs)["card_embeddings"]
        if self.use_pretrained:
            specs = {"card_embeddings": ((len(inputs["card_types"]), self.embed_dim), torch.float32)}
            output = self.extra["card_embedding"].run(inputs, specs, use_cuda_graph=use_graph)
            return output["card_embeddings"]

        # Learn card attributes from PPO while retaining the shared Jina text space.
        attributes = models["CardEncoder"](
            inputs["card_types"], inputs["card_special_types"], inputs["card_mana_costs"],
            inputs["card_attacks"], inputs["card_defends"], inputs["card_has_state"], inputs["card_color_identity"]
        )
        return attributes + inputs["text_embeddings"]

    def _action_features(self, features: dict) -> tuple:
        """Apply the same feature selection to candidates and recorded history.

        Args:
            features: Action tokens and prior statistics.
        Returns:
            Selected tokens, prior mean and prior standard deviation.
        """
        planner, mean, std = features["planner"], features["mean_p"], features["std_p"]
        # Without Stage 1 these slots carry raw action features instead.
        if self.use_pretrained and not self.use_planner:
            planner = torch.zeros_like(planner)
        if not self.use_pretrained or not self.use_prior:
            mean, std = torch.zeros_like(mean), torch.zeros_like(std)
        return planner, mean, std

    def _build_entity_features(self,batch,models,flat_time_mask,valid_indices,batch_size,time_steps):
        """Encode cards and append dynamic board attributes.

        Args:
            batch: Collated policy inputs.
            models: Networks for the active policy.
            flat_time_mask: Valid decisions in flattened batch order.
            valid_indices: Positions used to restore padded sequences.
            batch_size: Number of sequences.
            time_steps: Padded sequence length.
        Returns:
            Entity features and their occupancy mask.
        """
        if "_packed_entities" in batch:
            return self._build_packed_entity_features(batch,models,valid_indices,batch_size,time_steps)

        state=batch["rl_state"]
        device=self.extra["device"]
        card_mask=self._select_zone_field(state,self.rl_zone_paths,"card_mask",flat_time_mask).bool()
        num_states,num_entities=card_mask.shape
        flat_mask=card_mask.reshape(-1)
        slots=flat_mask.nonzero(as_tuple=False).squeeze(-1)
        card_embeddings=torch.zeros((num_states*num_entities,self.embed_dim),dtype=torch.float32,device=device)

        if slots.numel()>0:
            descriptions=self._flatten_zone_descriptions(state,self.rl_zone_paths,valid_indices,time_steps)
            descriptions=[descriptions[index] for index in slots.detach().cpu().tolist()]
            feature_inputs={
                "text_embeddings":models["TextEncoder"](descriptions,device=device),
                "card_mask":flat_mask.index_select(0,slots)
            }
            fields={
                "card_types":("card_types",torch.long),
                "card_special_types":("card_special_types",torch.float32),
                "card_mana_costs":("card_costs",torch.float32),
                "card_color_identity":("card_color_identity",torch.float32),
                "card_attacks":("card_atks",torch.float32),
                "card_defends":("card_hps",torch.float32),
                "card_has_state":("card_has_state",torch.float32)
            }
            for name,(field,dtype) in fields.items():
                value=self._select_zone_field(state,self.rl_zone_paths,field,flat_time_mask)
                feature_inputs[name]=value.flatten(0,1).index_select(0,slots).to(dtype=dtype)

            # Encode only occupied slots before restoring board order.
            encoded = self._encode_cards(feature_inputs, models, batch.get("_feature_graph", False))
            card_embeddings.index_copy_(0,slots,encoded)

        card_embeddings=card_embeddings.view(num_states,num_entities,self.embed_dim)
        dynamic_fields=("card_base_atks","card_base_hps","card_tapped","card_tapped_valid","card_is_attacker")
        dynamic_features=torch.stack([
            self._select_zone_field(state,self.rl_zone_paths,field,flat_time_mask)
            for field in dynamic_fields
        ],dim=-1).float()
        entity_features=torch.cat([card_embeddings,dynamic_features],dim=-1)
        entity_features=entity_features.masked_fill(~card_mask.unsqueeze(-1),0.0)
        entity_features=self._restore_time(entity_features,valid_indices,batch_size,time_steps)
        entity_mask=self._restore_time(card_mask,valid_indices,batch_size,time_steps)
        return entity_features,entity_mask

    @staticmethod
    def _build_candidate_layout(candidates):
        encoded=candidates["mask"][:,0].bool() & candidates["has_card"][:,0].bool() & (candidates["actions"][:,0]>=0)
        rows,cols=encoded.nonzero(as_tuple=True)
        count=rows.numel()
        capacity=1 << max(0,count-1).bit_length()
        layout={
            "state_ids":torch.zeros(capacity,dtype=torch.long),
            "candidate_ids":torch.zeros(capacity,dtype=torch.long),
            "valid":torch.arange(capacity)<count,
            "count":count
        }
        layout["state_ids"][:count]=rows
        layout["candidate_ids"][:count]=cols
        return layout

    def _build_candidate_features(self,batch,models,flat_time_mask,valid_indices,batch_size,time_steps):
        """Encode legal actions and retain the features needed for history.

        Args:
            batch: Collated policy inputs.
            models: Networks for the active policy.
            flat_time_mask: Valid decisions in flattened batch order.
            valid_indices: Positions used to restore padded sequences.
            batch_size: Number of sequences.
            time_steps: Padded sequence length.
        Returns:
            Candidate vectors, masks and action history features.
        """
        state=batch["action_embedding_state"]
        candidates=batch["candidates"]
        device=self.extra["device"]

        global_state=self._select_time(state["global_state"],flat_time_mask)
        fields=batch.get("_packed_action")

        if fields is None:
            names=(
                "card_types","card_costs","card_color_identity","card_special_types",
                "card_atks","card_hps","card_has_state","card_is_attacker","card_mask"
            )
            fields={
                name:self._select_zone_field(state,self.action_zone_paths,name,flat_time_mask)
                for name in names
            }

        entity_card_types=fields["card_types"]
        entity_card_costs=fields["card_costs"]
        entity_card_color_identity=fields["card_color_identity"]
        entity_card_special_types=fields["card_special_types"]
        entity_card_atks=fields["card_atks"]
        entity_card_hps=fields["card_hps"]
        entity_card_has_state=fields["card_has_state"]
        entity_card_is_attacker=fields["card_is_attacker"]
        entity_card_mask=fields["card_mask"].bool()
        stack_player_one_hot=self._select_time(state["stack_extra"]["player_one_hot"],flat_time_mask)

        candidate_actions=self._select_time(candidates["actions"],flat_time_mask).long()
        candidate_card_types=self._select_time(candidates["card_types"],flat_time_mask).long()
        candidate_special_types=self._select_time(candidates["special_types"],flat_time_mask).float()
        candidate_mana_costs=self._select_time(candidates["mana_costs"],flat_time_mask).float()
        candidate_color_identity=self._select_time(candidates["color_identity"],flat_time_mask).float()
        candidate_attacks=self._select_time(candidates["attacks"],flat_time_mask).float()
        candidate_defends=self._select_time(candidates["defends"],flat_time_mask).float()
        candidate_has_state=self._select_time(candidates["has_state"],flat_time_mask).float()
        candidate_has_card=self._select_time(candidates["has_card"],flat_time_mask).bool()
        candidate_mask=self._select_time(candidates["mask"],flat_time_mask).bool()
        candidate_indices=self._select_time(candidates["indices"],flat_time_mask).long()

        num_states,num_candidates=candidate_actions.shape
        descriptions=self._flatten_candidate_descriptions(candidates,valid_indices,time_steps)
        candidate_text_embeddings=models["TextEncoder"](descriptions,device=device).view(num_states,num_candidates,-1)

        feature_inputs={
            "global_state":global_state.float(),
            "entity_card_types":entity_card_types.long(),
            "entity_card_costs":entity_card_costs.float(),
            "entity_card_color_identity":entity_card_color_identity.float(),
            "entity_card_special_types":entity_card_special_types.float(),
            "entity_card_atks":entity_card_atks.float(),
            "entity_card_hps":entity_card_hps.float(),
            "entity_card_has_state":entity_card_has_state.float(),
            "entity_card_is_attacker":entity_card_is_attacker.float(),
            "entity_card_mask":entity_card_mask,
            "stack_player_one_hot":stack_player_one_hot.float(),
            "candidate_actions":candidate_actions,
            "candidate_text_embeddings":candidate_text_embeddings,
            "candidate_card_types":candidate_card_types,
            "candidate_special_types":candidate_special_types,
            "candidate_mana_costs":candidate_mana_costs,
            "candidate_color_identity":candidate_color_identity,
            "candidate_attacks":candidate_attacks,
            "candidate_defends":candidate_defends,
            "candidate_has_state":candidate_has_state,
            "candidate_has_card":candidate_has_card,
            "candidate_mask":candidate_mask
        }
        output_specs={
            "planner":((num_states,num_candidates,4,self.planner_dim),torch.float32),
            "mean_p":((num_states,num_candidates,self.q_dim),torch.float32),
            "std_p":((num_states,num_candidates,self.q_dim),torch.float32)
        }
        encode_mask=candidate_mask & candidate_has_card & (candidate_actions>=0)
        layout=batch.get("_candidate_layout")
        has_candidates=layout["count"]>0 if layout is not None else encode_mask.any().item()
        if not self.use_pretrained:
            # Preserve target and source identity even for duplicate cards.
            attributes = models["CardEncoder"](
                candidate_card_types, candidate_special_types, candidate_mana_costs,
                candidate_attacks, candidate_defends, candidate_has_state, candidate_color_identity
            )
            actions = models["ActionEncoder"](candidate_actions.clamp_min(0))
            slots = models["SlotEncoder"](candidate_indices.clamp_min(0))
            tokens = torch.stack((candidate_text_embeddings, attributes, actions, slots), dim=2)
            planner = tokens.masked_fill(~encode_mask[..., None, None], 0.0)
            prior = planner.new_zeros((num_states, num_candidates, self.q_dim))
            feature_outputs = {"planner": planner, "mean_p": prior, "std_p": prior}
        elif has_candidates and self.trainable_features:
            # Keep a normal autograd path for the trainable feature architecture.
            feature_outputs = models["TransitionFeatures"](
                "action_embedding", feature_inputs, candidate_layout=layout
            )
        elif has_candidates:
            feature_outputs=self.extra["action_embedding"].run(
                feature_inputs,output_specs,candidate_layout=layout,
                use_cuda_graph=batch.get("_feature_graph",False)
            )
        else:
            feature_outputs={
                name:torch.zeros(shape,dtype=dtype,device=device)
                for name,(shape,dtype) in output_specs.items()
            }

        # Special actions use their own embeddings in CandidateEncoder.
        planner, mean_p, std_p = self._action_features(feature_outputs)

        special_action_ids=torch.where(candidate_indices<=1,candidate_indices,torch.full_like(candidate_indices,-1))

        candidate_features=models["CandidateEncoder"](
            planner.reshape(num_states*num_candidates,4,self.planner_dim),
            mean_p.reshape(num_states*num_candidates,self.q_dim),
            std_p.reshape(num_states*num_candidates,self.q_dim),
            special_action_ids.reshape(-1)
        )
        candidate_features=candidate_features.view(num_states,num_candidates,self.embed_dim)
        candidate_features=candidate_features.masked_fill(~candidate_mask.unsqueeze(-1),0.0)

        return {
            "features":self._restore_time(candidate_features,valid_indices,batch_size,time_steps),
            "mask":self._restore_time(candidate_mask,valid_indices,batch_size,time_steps),
            "planner":planner,
            "mean_p":mean_p,
            "std_p":std_p
        }

    def _policy_forward(self,inputs,models,single_step=False):
        state_transformer=models["StateTransformer"]
        if single_step:
            state_transformer=getattr(state_transformer,"forward_step",state_transformer)

        state_keys=(
            "global_scalars","entity_features","candidate_features",
            "planner","mean_p","std_p","lengths","six_available",
            "special_action_ids","entity_mask","candidate_mask",
            "stack_owner","stack_action"
        )
        state_result=state_transformer(**{
            key:inputs[key] for key in state_keys
        })

        actor_state=(inputs["actor_h"],inputs["actor_c"])
        critic_state=(inputs["critic_h"],inputs["critic_c"])

        actor_output,actor_state_out=models["TemporalBlockActor"](
            state_result["state_features"],inputs["lengths"],actor_state
        )
        critic_output,critic_state_out=models["TemporalBlockCritic"](
            state_result["state_features"],inputs["lengths"],critic_state
        )

        flat_time_mask=None if single_step else inputs["time_mask"].reshape(-1)

        actor_features=self._select_time(actor_output,flat_time_mask)
        critic_features=self._select_time(critic_output,flat_time_mask)
        candidate_features=self._select_time(state_result["all_candidates"],flat_time_mask)
        candidate_mask=self._select_time(inputs["candidate_mask"],flat_time_mask)

        logits=models["Actor"](actor_features,candidate_features,candidate_mask)
        value=models["Critic"](critic_features)

        return state_result,actor_output,actor_state_out,critic_output,critic_state_out,logits,value

    def _create_policy_graph_layout(self,settings):
        batch_names=(
            "global_scalars","entity_features","candidate_features",
            "planner","mean_p","std_p","lengths","six_available",
            "special_action_ids","entity_mask","candidate_mask",
            "stack_owner","stack_action","time_mask"
        )
        input_axes={name:{0:"batch"} for name in batch_names}

        for name in ("actor_h","actor_c","critic_h","critic_c"):
            input_axes[name]={1:"batch"}

        for name in ("candidate_features","candidate_mask"):
            input_axes[name][2]="candidate"

        state_axes={
            "state_features":{0:"batch"},
            "all_candidates":{0:"batch",2:"candidate"},
            "last_state_feature":{0:"batch"},
            "last_candidates":{0:"batch",1:"candidate"},
            "last_candidate_mask":{0:"batch",1:"candidate"},
            "time_mask":{0:"batch"}
        }
        state_axes["_graph_distribution"]={
            "slot":{0:"batch"},
            "log_prob":{0:"batch"},
            "probs":{0:"batch",1:"candidate"},
            "entropy":{0:"batch"}
        }
        output_axes={
            "state":state_axes,
            "actor_output":{0:"batch"},
            "actor_state":{"h":{1:"batch"},"c":{1:"batch"}},
            "critic_output":{0:"batch"},
            "critic_state":{"h":{1:"batch"},"c":{1:"batch"}},
            "logits":{0:"batch",1:"candidate"},
            "value":{0:"batch"}
        }

        return TensorBucketLayout(
            buckets={
                "batch":settings.get("batch_buckets",(8,32)),
                "candidate":settings.get("candidate_buckets",(4,8,32))
            },
            input_axes=input_axes,
            output_axes=output_axes,
            padding_values={
                "lengths":1,
                "time_mask":True,
                "special_action_ids":-1
            },
            padding_hook=self._fill_policy_graph_padding
        )

    def _fill_policy_graph_padding(self,buffers,inputs):
        batch=inputs["global_scalars"].shape[0]

        if buffers["global_scalars"].shape[0]>batch:
            buffers["candidate_mask"][batch:,:,0]=True

    def _policy_graph_forward(self,inputs,models):
        state,actor,actor_state,critic,critic_state,logits,value=self._policy_forward(
            inputs,models,single_step=True
        )

        dist=torch.distributions.Categorical(logits=logits,validate_args=False)
        slot=(
            logits.argmax(dim=-1)
            if getattr(self,"deterministic_actions",False)
            else dist.sample()
        )
        state=dict(state,_graph_distribution={
            "slot":slot,
            "log_prob":dist.log_prob(slot),
            "probs":dist.probs,
            "entropy":dist.entropy()
        })

        return {
            "state":state,
            "actor_output":actor,
            "actor_state":{"h":actor_state[0],"c":actor_state[1]},
            "critic_output":critic,
            "critic_state":{"h":critic_state[0],"c":critic_state[1]},
            "logits":logits,
            "value":value
        }

    def clear_policy_graphs(self):
        self._policy_graph_runner=None
        self._policy_graph_layout=None
        self._policy_graph_models=None

    def _run_policy_forward(self,inputs,models,single_step=False):
        """Select eager execution or replay for the complete registered policy.

        Args:
            inputs: Public and variant-specific policy tensors.
            models: Active networks referenced by the policy.
            single_step: Whether the batch is eligible for inference graph replay.
        Returns:
            Policy states, recurrent outputs, logits and value predictions.
        Side effects:
            Captures graph buckets and invalidates them when registered models change.
        """
        settings=self.config.get("extra",{}).get("cuda_graph",{})
        names = self.policy_modules
        enabled=(
            settings.get("enabled",False)
            and single_step
            and not torch.is_grad_enabled()
            and inputs["global_scalars"].is_cuda
            and all(not models[name].training for name in names)
            and hasattr(models["StateTransformer"],"forward_step")
            and hasattr(models["TemporalBlockActor"],"forward_step")
            and hasattr(models["TemporalBlockCritic"],"forward_step")
        )

        if not enabled:
            return self._policy_forward(inputs,models,single_step=single_step)

        identity=tuple(id(models[name]) for name in names)+(bool(getattr(self,"deterministic_actions",False)),)

        if getattr(self,"_policy_graph_models",None)!=identity:
            self.clear_policy_graphs()
            self._policy_graph_models=identity

        if getattr(self,"_policy_graph_runner",None) is None:
            bucketed=settings.get("bucketed",False)
            self._policy_graph_layout=None

            if bucketed:
                self._policy_graph_layout=self._create_policy_graph_layout(settings)

            self._policy_graph_runner=CudaGraphRunner(
                max_graphs=settings.get("max_graphs",6 if bucketed else 2),
                capture_after=settings.get("capture_after",3)
            )

        def forward(static_inputs):
            return self._policy_graph_forward(static_inputs,models)

        result=self._policy_graph_runner.run(
            forward,inputs,layout=self._policy_graph_layout
        )

        return (
            result["state"],
            result["actor_output"],
            (result["actor_state"]["h"],result["actor_state"]["c"]),
            result["critic_output"],
            (result["critic_state"]["h"],result["critic_state"]["c"]),
            result["logits"],
            result["value"]
        )

    def _extra_policy_inputs(self, batch, models, single_step):
        """Allow policy variants to extend the shared inference and training inputs.

        Args:
            batch: Current observations and recurrent states.
            models: Active network modules.
            single_step: Whether the batch contains one live decision per player.
        Returns:
            Additional tensors for the same policy forward path.
        """
        return {}

    def predict(self,batch,models,isTrain,step,epoch):
        """Score recorded actions or sample a decision for a rollout.

        Args:
            batch: Padded sequences or live decisions.
            models: Active policy networks.
            isTrain: Disable single-step inference during training.
            step: Current optimizer step.
            epoch: Current training epoch.
        Returns:
            The enriched input batch.
        Side effects:
            Stores predictions and recurrent outputs in the batch.
        """
        global_scalars=batch["rl_state"]["global_scalars"]
        batch_size,time_steps=global_scalars.shape[:2]
        device=global_scalars.device

        single_step=batch.get("_single_step",False) and not isTrain
        lengths,time_mask,flat_time_mask,valid_indices=self._build_time_layout(batch["lengths"],time_steps,device,single_step=single_step)
        entity_features,entity_mask=self._build_entity_features(batch,models,flat_time_mask,valid_indices,batch_size,time_steps)
        candidates=self._build_candidate_features(batch,models,flat_time_mask,valid_indices,batch_size,time_steps)

        stack_extra=batch["rl_state"]["stack_extra"]

        # History must follow the same ablation as newly scored actions.
        planner, mean_p, std_p = self._action_features(batch)
        policy_inputs={
            "global_scalars":global_scalars,
            "entity_features":entity_features,
            "candidate_features":candidates["features"],
            "planner":planner,
            "mean_p":mean_p,
            "std_p":std_p,
            "lengths":lengths,
            "six_available":batch["six_available"],
            "special_action_ids":batch["special_action_ids"],
            "entity_mask":entity_mask,
            "candidate_mask":candidates["mask"],
            "stack_owner":stack_extra["player_one_hot"],
            "stack_action":stack_extra["action_number"],
            "actor_h":batch["actor_state_in"]["h"],
            "actor_c":batch["actor_state_in"]["c"],
            "critic_h":batch["critic_state_in"]["h"],
            "critic_c":batch["critic_state_in"]["c"],
            "time_mask":time_mask
        }

        # Extend the same captured forward instead of running a second value pass.
        policy_inputs.update(self._extra_policy_inputs(batch, models, single_step))

        state_result,actor_output,actor_state_out,critic_output,critic_state_out,logits,value=self._run_policy_forward(
            policy_inputs,models,single_step=single_step
        )

        training_action="action" in batch
        sampled=state_result.pop("_graph_distribution",None)
        dist=None if sampled is not None else torch.distributions.Categorical(logits=logits)

        if training_action:
            candidate_slot=self._select_time(batch["action"],flat_time_mask).long()
        elif sampled is not None:
            candidate_slot=sampled["slot"]
        elif getattr(self,"deterministic_actions",False):
            candidate_slot=logits.argmax(dim=-1)
        else:
            candidate_slot=dist.sample()

        action_log_prob=(
            sampled["log_prob"]
            if sampled is not None
            else dist.log_prob(candidate_slot)
        )

        batch.update(state_result)
        batch["temporal_feature_actor"]=actor_output
        batch["temporal_feature_critic"]=critic_output
        batch["actor_state_out"]={"h":actor_state_out[0],"c":actor_state_out[1]}
        batch["critic_state_out"]={"h":critic_state_out[0],"c":critic_state_out[1]}
        batch["time_mask"]=time_mask
        batch["dist"]=dist

        probabilities=sampled["probs"] if sampled is not None else dist.probs
        entropy=sampled["entropy"] if sampled is not None else dist.entropy()


        batch["logits"]=self._restore_time(logits,valid_indices,batch_size,time_steps)
        batch["actions"]=self._restore_time(probabilities,valid_indices,batch_size,time_steps)
        batch["entropy"]=self._restore_time(entropy,valid_indices,batch_size,time_steps)
        batch["value"]=self._restore_time(value,valid_indices,batch_size,time_steps)
        batch["candidate_slot"]=self._restore_time(candidate_slot,valid_indices,batch_size,time_steps)
        batch["new_prob_log"]=self._restore_time(action_log_prob,valid_indices,batch_size,time_steps)

        if training_action:
            return batch

        batch["sampled_log_prob"]=batch["new_prob_log"]
        row_indices=torch.arange(candidate_slot.shape[0],device=device)

        selected_planner=candidates["planner"][row_indices,candidate_slot]
        selected_mean=candidates["mean_p"][row_indices,candidate_slot]
        selected_std=candidates["std_p"][row_indices,candidate_slot]
        candidate_indices=self._select_time(batch["candidates"]["indices"],flat_time_mask)
        environment_action=candidate_indices[row_indices,candidate_slot]

        batch["selected_planner"]=self._restore_time(selected_planner,valid_indices,batch_size,time_steps)
        batch["selected_mean"]=self._restore_time(selected_mean,valid_indices,batch_size,time_steps)
        batch["selected_std"]=self._restore_time(selected_std,valid_indices,batch_size,time_steps)
        batch["environment_action"]=self._restore_time(environment_action,valid_indices,batch_size,time_steps)

        actions=batch["environment_action"][:,0]
        batch["action"]=int(actions[0].item()) if batch_size==1 else actions
        return batch

    @torch.no_grad()
    def choose_action(self,batch,extra_keys=None,isTrain=False):
        extra_keys=extra_keys or []
        models=self.models

        for model in models.values():
            model.train() if isTrain else model.eval()

        if isTrain:
            batch=[
                self.dataset.get_sample_preprocess(state,extra_keys)
                for state in batch
            ]
            batch=self.dataset.collate_state(batch,extra_keys,prepared=True)
        else:
            compact=self.config.get("extra",{}).get("cuda_graph",{}).get("frozen_features",False)
            batch=self.dataset.collate_inference(
                batch,extra_keys,compact=compact
            )

        batch["_single_step"]=(
            not isTrain
            and batch["rl_state"]["global_scalars"].shape[1]==1
            and bool((batch["lengths"]==1).all().item())
        )
        batch["_feature_graph"]=(
            batch["_single_step"]
            and self.config.get("extra",{}).get("cuda_graph",{}).get("frozen_features",False)
        )

        if batch["_single_step"]:
            batch["_candidate_layout"]=self._build_candidate_layout(batch["candidates"])
            if "_packed_entities" not in batch:
                batch=self._pack_inference_features(batch)

        if batch["_feature_graph"] and self.extra["device"].type=="cuda":
            if getattr(self,"_inference_input_buffer",None) is None:
                self._inference_input_buffer=CudaInputBuffer()
            batch=self._inference_input_buffer.run(batch,self.extra["device"])
        else:
            batch = batch_to_cuda(batch, self.device_index)

        return self.predict(batch,models,isTrain,self.step,self.epoch)

    def prepare_inference_results(self,batch):
        fields=(
            "environment_action","candidate_slot","selected_planner",
            "selected_mean","selected_std","sampled_log_prob","value"
        )
        result={name:batch[name].detach().cpu().numpy().copy() for name in fields}
        for name in ("actor_state_in","critic_state_in","actor_state_out","critic_state_out"):
            result[name]={
                key:batch[name][key].detach().cpu().numpy().copy()
                for key in ("h","c")
            }
        return result

    def build_inference_result(self,batch,index):
        if torch.is_tensor(batch["environment_action"]):
            batch=self.prepare_inference_results(batch)

        def get_lstm_state(key):
            return tuple(batch[key][name][:,index:index+1].copy() for name in ("h","c"))

        result={"action":int(batch["environment_action"][index,0])}
        fields=(
            "candidate_slot","selected_planner","selected_mean",
            "selected_std","sampled_log_prob","value"
        )
        for name in fields:
            result[name]=batch[name][index,0:1]
        for name in ("actor_state_in","critic_state_in","actor_state_out","critic_state_out"):
            result[name]=get_lstm_state(name)
        return result


    @staticmethod
    def _cpu_zone_field(state,paths,field):
        values=[state[group][zone][field][:,0].detach().numpy() for group,zone in paths]
        return np.concatenate(values,axis=1)

    def _pack_inference_features(self,batch):
        state=batch["rl_state"]
        action_state=batch["action_embedding_state"]
        card_mask=self._cpu_zone_field(state,self.rl_zone_paths,"card_mask").astype(np.bool_)
        slots=np.flatnonzero(card_mask.reshape(-1))
        descriptions=[]

        for row in range(card_mask.shape[0]):
            for group,zone in self.rl_zone_paths:
                descriptions.extend(state[group][zone]["descriptions"][row][0])

        fields={
            "card_types":("card_types",np.int64),
            "card_special_types":("card_special_types",np.float32),
            "card_mana_costs":("card_costs",np.float32),
            "card_color_identity":("card_color_identity",np.float32),
            "card_attacks":("card_atks",np.float32),
            "card_defends":("card_hps",np.float32),
            "card_has_state":("card_has_state",np.float32)
        }
        inputs={"card_mask":torch.ones(len(slots),dtype=torch.bool)}

        for name,(field,dtype) in fields.items():
            value=self._cpu_zone_field(state,self.rl_zone_paths,field)
            value=value.reshape((-1,)+value.shape[2:])[slots].astype(dtype,copy=False)
            inputs[name]=torch.from_numpy(value)

        dynamic_fields=("card_base_atks","card_base_hps","card_tapped","card_tapped_valid","card_is_attacker")
        dynamic=np.stack([
            self._cpu_zone_field(state,self.rl_zone_paths,field)
            for field in dynamic_fields
        ],axis=-1)

        batch["_packed_entities"]={
            "inputs":inputs,
            "slots":torch.from_numpy(slots),
            "count":len(slots),
            "descriptions":[descriptions[index] for index in slots],
            "mask":torch.from_numpy(card_mask),
            "dynamic":torch.from_numpy(dynamic)
        }

        action_fields=(
            "card_types","card_costs","card_color_identity","card_special_types",
            "card_atks","card_hps","card_has_state","card_is_attacker","card_mask"
        )
        batch["_packed_action"]={
            field:torch.from_numpy(self._cpu_zone_field(action_state,self.action_zone_paths,field))
            for field in action_fields
        }

        for value in (state,action_state):
            value.pop("card_zones")
            value.pop("board_zones")
        return batch

    def _build_packed_entity_features(self,batch,models,valid_indices,batch_size,time_steps):
        """Encode the occupied cards supplied by the inference packer.

        Args:
            batch: Collated policy inputs.
            models: Networks for the active policy.
            valid_indices: Positions used to restore padded sequences.
            batch_size: Number of sequences.
            time_steps: Padded sequence length.
        Returns:
            Entity features and their occupancy mask.
        """
        packed=batch["_packed_entities"]
        card_mask=packed["mask"]
        num_states,num_entities=card_mask.shape
        count=packed["count"]
        card_embeddings=torch.zeros(
            (num_states*num_entities,self.embed_dim),
            dtype=torch.float32,device=self.extra["device"]
        )

        if count:
            inputs=dict(packed["inputs"])
            inputs["text_embeddings"]=models["TextEncoder"](packed["descriptions"],device=self.extra["device"])
            # Encode only occupied slots before restoring board order.
            encoded = self._encode_cards(inputs, models, batch.get("_feature_graph", False))
            card_embeddings.index_copy_(0,packed["slots"],encoded)

        card_embeddings=card_embeddings.view(num_states,num_entities,self.embed_dim)
        entity_features=torch.cat([card_embeddings,packed["dynamic"].float()],dim=-1)
        entity_features=entity_features.masked_fill(~card_mask.unsqueeze(-1),0.0)
        entity_features=self._restore_time(entity_features,valid_indices,batch_size,time_steps)
        entity_mask=self._restore_time(card_mask,valid_indices,batch_size,time_steps)
        return entity_features,entity_mask