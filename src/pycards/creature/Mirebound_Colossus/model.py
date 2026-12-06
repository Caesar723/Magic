from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Mirebound_Colossus(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 1, 'heal': 1}
        self.fixed_id:int=10098
        self.name:str='Mirebound Colossus'
        self.power:int=3
        self.live:int=4
        self.actual_power:int=3
        self.actual_live:int=4
        self.type_creature:str='Plant Giant'
        self.type:str='Creature'
        self.mana_cost:str='2BG'
        self.color:str='green'
        self.type_card:str='Plant Giant'
        self.rarity:str='Uncommon'
        self.content:str='Whenever another creature you control dies, this creature gets +{power}/+{toughness} until it leaves the battlefield and you gain {heal} life.'
        self.image_path:str="cards/creature/Mirebound Colossus/image.jpg"

    async def when_a_creature_die(self,creature:"Card",player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield or creature is self or creature.player is not player:
                return
            buff=StateBuff(self,self,self.effect_params["power"],self.effect_params["toughness"])
            self.gain_buff(buff,self)
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
