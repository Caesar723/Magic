from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Suncrest_Captain(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 1}
        self.fixed_id:int=10009
        self.name:str='Suncrest Captain'
        self.power:int=3
        self.live:int=3
        self.actual_power:int=3
        self.actual_live:int=3
        self.type_creature:str='Human Soldier'
        self.type:str='Creature'
        self.mana_cost:str='3W'
        self.color:str='gold'
        self.type_card:str='Human Soldier'
        self.rarity:str='Uncommon'
        self.content:str='Vigilance. When this creature enters the battlefield, other creatures you control get +{power}/+{toughness} until end of turn.'
        self.image_path:str="cards/creature/Suncrest Captain/image.jpg"
        self.flag_dict['Vigilance']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield):
                if target is self:
                    continue
                buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
                buff.set_end_of_turn(player.room.active_player)
                target.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
