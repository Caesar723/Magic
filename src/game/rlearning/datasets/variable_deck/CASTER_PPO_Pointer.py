import numpy as np
import torch

from game.rlearning.utils.baseDataset import BaseDataset
from game.rlearning.utils.data import batch_to_cuda
import game.rlearning.utils.log as log
from game.rlearning.rollout.caster_trajectory import ACTION_CARD_ZONES, RL_CARD_ZONES, BOARD_ZONES, ENTITY_FIELDS
from game.rlearning.rollout.caster_trajectory import nested_get, get_candidate_slot, process_entity_zone, process_global_state, process_stack_extra
from game.rlearning.rollout.caster_trajectory import process_action_embedding_state, process_rl_state, process_candidates, process_frame, build_sequence



def scalar_value(value):
    if torch.is_tensor(value):
        return value.detach().cpu().item()
    return np.asarray(value).item()




def collate_lstm_states(states,hidden_dim):
    hidden=[]
    cell=[]

    for state in states:
        if state is None:
            h=torch.zeros((1,1,hidden_dim),dtype=torch.float32)
            c=torch.zeros_like(h)
        else:
            h,c=state
            h=torch.as_tensor(h,dtype=torch.float32).detach().cpu().clone()
            c=torch.as_tensor(c,dtype=torch.float32).detach().cpu().clone()
        hidden.append(h)
        cell.append(c)

    return {
        "h":torch.cat(hidden,dim=1),
        "c":torch.cat(cell,dim=1)
    }

def pad_nested_frames(sequences,state_key,time_steps):
    batch_size=len(sequences)
    template=sequences[0]["frames"][0][state_key]

    def pad_value(value,path):
        if isinstance(value,dict):
            return {
                key:pad_value(item,path+(key,))
                for key,item in value.items()
            }

        if isinstance(value,list):
            slot_count=len(value)
            result=[
                [[""]*slot_count for _ in range(time_steps)]
                for _ in range(batch_size)
            ]

            for batch_index,sequence in enumerate(sequences):
                for time_index,frame in enumerate(sequence["frames"]):
                    current=nested_get(frame[state_key],path)
                    result[batch_index][time_index][:len(current)]=current

            return result

        value=np.asarray(value)
        result=np.zeros((batch_size,time_steps)+value.shape,dtype=value.dtype)

        for batch_index,sequence in enumerate(sequences):
            for time_index,frame in enumerate(sequence["frames"]):
                result[batch_index,time_index]=nested_get(frame[state_key],path)

        return torch.from_numpy(result)

    return pad_value(template,())


def pad_candidates(sequences,time_steps):
    batch_size=len(sequences)
    max_candidates=max(
        len(frame["candidates"]["indices"])
        for sequence in sequences
        for frame in sequence["frames"]
    )
    if max_candidates<1:
        raise ValueError("Every valid timestep must have at least one candidate")

    first=sequences[0]["frames"][0]["candidates"]
    tensor_fields=(
        "indices","actions","card_types","special_types","mana_costs",
        "color_identity","attacks","defends","has_state","has_card","mask"
    )
    result={}

    for field in tensor_fields:
        value=np.asarray(first[field])
        fill_value=-1 if field in ("indices","actions") else 0
        output=np.full(
            (batch_size,time_steps,max_candidates)+value.shape[1:],
            fill_value,
            dtype=value.dtype
        )

        for batch_index,sequence in enumerate(sequences):
            for time_index,frame in enumerate(sequence["frames"]):
                current=frame["candidates"][field]
                output[batch_index,time_index,:len(current)]=current

        result[field]=torch.from_numpy(output)

    descriptions=[
        [[""]*max_candidates for _ in range(time_steps)]
        for _ in range(batch_size)
    ]

    for batch_index,sequence in enumerate(sequences):
        for time_index,frame in enumerate(sequence["frames"]):
            current=frame["candidates"]["descriptions"]
            descriptions[batch_index][time_index][:len(current)]=current

    result["descriptions"]=descriptions
    return result


def pad_temporal(sequences):
    batch_size=len(sequences)
    time_steps=max(item["length"] for item in sequences)
    planner_dim=sequences[0]["planner"].shape[-1]
    q_dim=sequences[0]["mean_p"].shape[-1]

    planner=np.zeros((batch_size,time_steps,4,planner_dim),dtype=np.float32)
    mean_p=np.zeros((batch_size,time_steps,q_dim),dtype=np.float32)
    std_p=np.zeros((batch_size,time_steps,q_dim),dtype=np.float32)
    six_available=np.zeros((batch_size,time_steps),dtype=np.bool_)
    special_action_ids=np.full((batch_size,time_steps),-1,dtype=np.int64)
    lengths=np.asarray([item["length"] for item in sequences],dtype=np.int64)

    for batch_index,item in enumerate(sequences):
        length=item["length"]
        planner[batch_index,:length]=item["planner"]
        mean_p[batch_index,:length]=item["mean_p"]
        std_p[batch_index,:length]=item["std_p"]
        six_available[batch_index,:length]=item["six_available"]
        special_action_ids[batch_index,:length]=item["special_action_ids"]

    return {
        "rl_state":pad_nested_frames(sequences,"rl_state",time_steps),
        "action_embedding_state":pad_nested_frames(
            sequences,
            "action_embedding_state",
            time_steps
        ),
        "candidates":pad_candidates(sequences,time_steps),
        "planner":torch.from_numpy(planner),
        "mean_p":torch.from_numpy(mean_p),
        "std_p":torch.from_numpy(std_p),
        "six_available":torch.from_numpy(six_available),
        "special_action_ids":torch.from_numpy(special_action_ids),
        "lengths":torch.from_numpy(lengths)
    }

class PPOAgentDataset(BaseDataset):
    def __init__(self,config):
        super().__init__(config)
        self.planner_dim=config["planner_dim"]
        self.q_dim=config["q_dim"]
        self.train_seq_len=config["train_seq_len"]
        self.actor_hidden_dim=config["model"]["TemporalBlockActor"]["hidden_dim"]
        self.critic_hidden_dim=config["model"]["TemporalBlockCritic"]["hidden_dim"]
        self.segments=[]

    def __len__(self):
        return len(self.segments)

    def __getitem__(self,index):
        start,end=self.segments[index]
        items=self.datas[start:end]
        states=[item["state"] for item in items]
        record=states[0]["decision_record"]

        return {
            "sequence":build_sequence(states,self.planner_dim,self.q_dim),
            "items":items,
            "actor_state_in":record["actor_state_in"],
            "critic_state_in":record["critic_state_in"]
        }

    def is_full(self):
        return len(self.datas)>self.config.get("max_store",1000)

    def clear_data(self):
        super().clear_data()
        self.segments=[]

    def normalize_advantage(self,advantage):
        return (advantage-advantage.mean())/(advantage.std(unbiased=False)+1e-5)

    def calculate_advantage(self,delta,done):
        gamma=self.config["ppo"]["gamma"]
        lambd=self.config["ppo"]["lambd"]
        advantage=torch.zeros_like(delta)
        current=torch.zeros((),dtype=delta.dtype,device=delta.device)

        for index in range(len(delta)-1,-1,-1):
            current=delta[index]+gamma*lambd*(1.0-done[index])*current
            advantage[index]=current

        return advantage

    def get_sample(self,state):
        state["sequence"]=build_sequence([state],self.planner_dim,self.q_dim)
        return state

    def select_states(self,batch,extra_keys):
        states=batch
        for key in extra_keys:
            states=[item[key] for item in states]
        return states

    def collate_state(self,batch,extra_keys=None,prepared=False):
        states=self.select_states(batch,extra_keys or [])

        if not prepared:
            for state in states:
                self.get_sample(state)

        result=pad_temporal([state["sequence"] for state in states])
        actor_states=[state["actor_state_in"] for state in states]
        critic_states=[state["critic_state_in"] for state in states]
        result["actor_state_in"]=collate_lstm_states(actor_states,self.actor_hidden_dim)
        result["critic_state_in"]=collate_lstm_states(critic_states,self.critic_hidden_dim)
        return result


    def log_data(self, trainer, batch_extra):
        results = [
            float(item["next_state"]["terminal_result"])
            for item in self.datas
            if bool(scalar_value(item["done"]))
        ]

        if not results:
            return

        games = len(results)
        wins = sum(result == 1.0 for result in results)
        losses = sum(result == -1.0 for result in results)
        draws = sum(result == 0.0 for result in results)

        success_rate = wins / games
        loss_rate = losses / games
        draw_rate = draws / games


        global_reward = sum(batch_extra["global_reward"])/ self.config["max_store"]
        reward_train = batch_extra["reward"].sum().item()/ self.config["max_store"]

        metrics = {
            "global_reward": global_reward,
            "reward_train": reward_train,
            "success_rate": success_rate,

        }

        for name, value in metrics.items():
            log.sw_scalar(name, value, trainer.step)

        if success_rate > 0.8:
            with open(f"{self.logdir}/great_model.txt","a",encoding="utf-8") as f:
                f.write(f"{trainer.step}\n")
        elif success_rate > 0.6:
            with open(f"{self.logdir}/good_model.txt","a",encoding="utf-8") as f:
                f.write(f"{trainer.step}\n")

    @torch.no_grad()
    def data_preprocess(self,trainer):
        actions=torch.tensor([int(item["action"]) for item in self.datas],dtype=torch.long)
        candidate_slots = torch.tensor(self.get_candidate_slots(), dtype=torch.long)
        rewards=torch.tensor([scalar_value(item["reward"]) for item in self.datas],dtype=torch.float32)
        done=torch.tensor([scalar_value(item["done"]) for item in self.datas],dtype=torch.float32)
        if trainer.rank==0 and done.bool().any():
            batch_extra={
                "reward":rewards,
                "done":done,
                "global_reward":[scalar_value(item["global_reward"]) for item in self.datas]
            }
            self.log_data(trainer,batch_extra)
        records=[item["state"]["decision_record"] for item in self.datas]
        values=torch.tensor([scalar_value(record["value"]) for record in records],dtype=torch.float32)
        old_prob_log=torch.tensor([scalar_value(record["sampled_log_prob"]) for record in records],dtype=torch.float32)
        next_values=torch.tensor([
            0.0 if scalar_value(item["done"]) else scalar_value(item["next_state"]["decision_record"]["value"])
            for item in self.datas
        ],dtype=torch.float32)

        delta=rewards+self.config["ppo"]["gamma"]*next_values*(1.0-done)-values
        advantage=self.calculate_advantage(delta,done)
        value_target=advantage+values
        advantage=self.normalize_advantage(advantage)

        clip_value=self.config["ppo"].get("clip_value_advantage",50.0)
        advantage=advantage.clamp(-clip_value,clip_value)

        for index,item in enumerate(self.datas):
            item["environment_action"]=actions[index]
            item["candidate_slot"]=candidate_slots[index]
            item["advantage"]=advantage[index]
            item["value_target"]=value_target[index]
            item["old_prob_log"]=old_prob_log[index]
        self.build_segments()
        return self.datas

    def build_segments(self):
        self.segments=[]
        start=0

        for index,item in enumerate(self.datas):
            end=index+1
            if scalar_value(item["done"]) or end-start>=self.train_seq_len:
                self.segments.append((start,end))
                start=end

        if start<len(self.datas):
            self.segments.append((start,len(self.datas)))

    def collate_fn(self,batch):
        result = self.collate_sequences([item["sequence"] for item in batch])
        batch_size=len(batch)
        time_steps=int(result["lengths"].max().item())
        lengths=result["lengths"]

        result["valid_mask"]=torch.arange(time_steps).unsqueeze(0)<lengths.unsqueeze(1)
        result["actor_state_in"]=collate_lstm_states([item["actor_state_in"] for item in batch],self.actor_hidden_dim)
        result["critic_state_in"]=collate_lstm_states([item["critic_state_in"] for item in batch],self.critic_hidden_dim)

        fields={
            "action":("candidate_slot",torch.long,0),
            "environment_action":("environment_action",torch.long,-1),
            "reward":("reward",torch.float32,0),
            "done":("done",torch.float32,0),
            "global_reward":("global_reward",torch.float32,0),
            "advantage":("advantage",torch.float32,0),
            "value_target":("value_target",torch.float32,0),
            "old_prob_log":("old_prob_log",torch.float32,0)
        }

        for target,(source,dtype,fill_value) in fields.items():
            values=torch.full((batch_size,time_steps),fill_value,dtype=dtype)
            for index,sample in enumerate(batch):
                items=sample["items"]
                values[index,:len(items)]=torch.tensor([scalar_value(item[source]) for item in items],dtype=dtype)
            result[target]=values

        return result

    @staticmethod
    def _inference_tensor(values,dtype):
        return torch.from_numpy(np.asarray(values,dtype=dtype)).unsqueeze(1)

    def _inference_zone(self,zones,descriptions=None,base_stats=False):
        result={
            name:self._inference_tensor([zone[name] for zone in zones],dtype)
            for name,dtype in ENTITY_FIELDS.items()
        }
        if descriptions is not None:
            result["descriptions"]=[[list(texts)] for texts in descriptions]
        if base_stats:
            for name in ("card_base_atks","card_base_hps"):
                result[name]=self._inference_tensor([zone[name] for zone in zones],np.float32)
        return result

    def _inference_state(self,states,action=False,include_entities=True):
        values=[state["action_embedding_state"] for state in states] if action else states
        card_zones=ACTION_CARD_ZONES if action else RL_CARD_ZONES
        global_key="global_state" if action else "global_scalars"
        result={
            global_key:self._inference_tensor(
                [process_global_state(state) for state in values],np.float32
            )
        }

        if include_entities:
            for group,names in (("card_zones",card_zones),("board_zones",BOARD_ZONES)):
                result[group]={}
                for name in names:
                    zones=[state[group][name] for state in values]
                    descriptions=None
                    if not action:
                        descriptions=[
                            state["action_embedding_state"][group][name]["card_descriptions"]
                            for state in states
                        ]
                    result[group][name]=self._inference_zone(
                        zones,descriptions,base_stats=not action
                    )

        fields=(("player_one_hot",np.float32),("action_number",np.int64))
        result["stack_extra"]={
            name:self._inference_tensor(
                [state["stack_extra"][name] for state in values],dtype
            )
            for name,dtype in fields
        }
        return result

    def _inference_candidates(self,states):
        batch_size=len(states)
        capacity=max(len(state["candidate_actions"]) for state in states)
        specs={
            "indices":((),np.int64,-1),
            "actions":((),np.int64,-1),
            "card_types":((),np.int64,0),
            "special_types":((20,),np.float32,0),
            "mana_costs":((6,),np.float32,0),
            "color_identity":((5,),np.float32,0),
            "attacks":((),np.float32,0),
            "defends":((),np.float32,0),
            "has_state":((),np.float32,0),
            "has_card":((),np.bool_,False),
            "mask":((),np.bool_,False)
        }
        arrays={
            name:np.full((batch_size,1,capacity)+shape,fill,dtype=dtype)
            for name,(shape,dtype,fill) in specs.items()
        }
        descriptions=[[[""]*capacity] for state in states]
        card_fields={
            "card_types":"card_type",
            "special_types":"special_type",
            "mana_costs":"mana_cost",
            "color_identity":"color_identity",
            "attacks":"attack",
            "defends":"defend",
            "has_state":"has_state"
        }

        for row,state in enumerate(states):
            for slot,candidate in enumerate(state["candidate_actions"]):
                arrays["indices"][row,0,slot]=candidate["index"]
                if candidate["action"] is not None:
                    arrays["actions"][row,0,slot]=candidate["action"]
                arrays["mask"][row,0,slot]=True
                card=candidate["card_info"]
                if card is None:
                    continue
                arrays["has_card"][row,0,slot]=True
                descriptions[row][0][slot]=card["description"]
                for name,source in card_fields.items():
                    arrays[name][row,0,slot]=card[source]

        result={name:torch.from_numpy(value) for name,value in arrays.items()}
        result["descriptions"]=descriptions
        return result

    def collate_inference(self,batch,extra_keys=None,compact=False):
        states=self.select_states(batch,extra_keys or [])
        if states and "_prepared_inference" in states[0]:
            if not compact:
                raise ValueError("Prepared input requires compact inference")

            packer=getattr(self,"inference_packer",None)
            if packer is None:
                raise RuntimeError("Inference packer has not been configured")

            return packer.combine([state["_prepared_inference"] for state in states])
        batch_size=len(states)
        planner=np.zeros((batch_size,1,4,self.planner_dim),dtype=np.float32)
        mean_p=np.zeros((batch_size,1,self.q_dim),dtype=np.float32)
        std_p=np.zeros_like(mean_p)
        six_available=np.zeros((batch_size,1),dtype=np.bool_)
        special_action_ids=np.full((batch_size,1),-1,dtype=np.int64)

        for index,state in enumerate(states):
            history=state.get("history",[])
            record=history[-1] if history and isinstance(history[-1],dict) else None
            if record is None:
                continue
            planner[index,0]=record["planner"]
            mean_p[index,0]=record["mean_p"]
            std_p[index,0]=record["std_p"]
            six_available[index,0]=True
            if int(record["action"]) in (0,1):
                special_action_ids[index,0]=int(record["action"])

        result={
            "rl_state":self._inference_state(states,include_entities=not compact),
            "action_embedding_state":self._inference_state(
                states,action=True,include_entities=not compact
            ),
            "candidates":self._inference_candidates(states),
            "planner":torch.from_numpy(planner),
            "mean_p":torch.from_numpy(mean_p),
            "std_p":torch.from_numpy(std_p),
            "six_available":torch.from_numpy(six_available),
            "special_action_ids":torch.from_numpy(special_action_ids),
            "lengths":torch.ones(batch_size,dtype=torch.long)
        }
        actor_states=[state["actor_state_in"] for state in states]
        critic_states=[state["critic_state_in"] for state in states]
        result["actor_state_in"]=collate_lstm_states(actor_states,self.actor_hidden_dim)
        result["critic_state_in"]=collate_lstm_states(critic_states,self.critic_hidden_dim)
        if compact:
            result.update(self._inference_features(states))
        return result

    @staticmethod
    def _raw_inference_field(states,paths,field,dtype):
        values=[
            np.asarray(
                [state[group][zone][field] for state in states],dtype=dtype
            )
            for group,zone in paths
        ]
        return np.concatenate(values,axis=1)

    def _inference_features(self,states):
        rl_paths=tuple(("card_zones",name) for name in RL_CARD_ZONES)
        rl_paths+=tuple(("board_zones",name) for name in BOARD_ZONES)
        action_paths=tuple(("card_zones",name) for name in ACTION_CARD_ZONES)
        action_paths+=tuple(("board_zones",name) for name in BOARD_ZONES)

        mask=self._raw_inference_field(states,rl_paths,"card_mask",np.bool_)
        slots=np.flatnonzero(mask.reshape(-1))
        descriptions=[]

        for state in states:
            for group,zone in rl_paths:
                descriptions.extend(
                    state["action_embedding_state"][group][zone]["card_descriptions"]
                )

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
            value=self._raw_inference_field(states,rl_paths,field,dtype)
            value=value.reshape((-1,)+value.shape[2:])[slots]
            inputs[name]=torch.from_numpy(value)

        dynamic_fields=(
            "card_base_atks","card_base_hps","card_tapped",
            "card_tapped_valid","card_is_attacker"
        )
        dynamic=np.stack([
            self._raw_inference_field(states,rl_paths,name,np.float32)
            for name in dynamic_fields
        ],axis=-1)

        action_states=[state["action_embedding_state"] for state in states]
        action_fields=(
            "card_types","card_costs","card_color_identity","card_special_types",
            "card_atks","card_hps","card_has_state","card_is_attacker","card_mask"
        )

        return {
            "_packed_entities":{
                "inputs":inputs,
                "slots":torch.from_numpy(slots),
                "count":len(slots),
                "descriptions":[descriptions[index] for index in slots],
                "mask":torch.from_numpy(mask),
                "dynamic":torch.from_numpy(dynamic)
            },
            "_packed_action":{
                name:torch.from_numpy(
                    self._raw_inference_field(
                        action_states,action_paths,name,ENTITY_FIELDS[name]
                    )
                )
                for name in action_fields
            }
        }

    def get_candidate_slots(self):
        return [get_candidate_slot(item["state"], item["action"]) for item in self.datas]

    def collate_sequences(self, sequences):
        return pad_temporal(sequences)