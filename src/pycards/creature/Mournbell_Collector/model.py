from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Mournbell_Collector(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 1, 'heal': 1}
        self.fixed_id:int=10044
        self.name:str='Mournbell Collector'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Human Warlock'
        self.type:str='Creature'
        self.mana_cost:str='2B'
        self.color:str='black'
        self.type_card:str='Human Warlock'
        self.rarity:str='Uncommon'
        self.content:str='Whenever another creature you control dies, this creature deals {damage} damage to your opponent and you gain {heal} life.'
        self.image_path:str="cards/creature/Mournbell Collector/image.jpg"

    async def when_a_creature_die(self,creature:"Card",player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield or creature is self or creature.player is not player:
                return
            await self.attact_to_object(opponent,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
