from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Shieldline_Veteran(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 2}
        self.fixed_id:int=10011
        self.name:str='Shieldline Veteran'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Human Soldier'
        self.type:str='Creature'
        self.mana_cost:str='2W'
        self.color:str='gold'
        self.type_card:str='Human Soldier'
        self.rarity:str='Uncommon'
        self.content:str='Whenever this creature starts a blocking combat, it gets +{power}/+{toughness} until end of turn.'
        self.image_path:str="cards/creature/Shieldline Veteran/image.jpg"

    async def when_start_defend(self,card:"Card",player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield:
                return
            buff=StateBuff(self,self,self.effect_params["power"],self.effect_params["toughness"])
            buff.set_end_of_turn(player.room.active_player)
            self.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
