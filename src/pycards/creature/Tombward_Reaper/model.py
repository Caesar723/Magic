from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Tombward_Reaper(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 3, 'heal': 3}
        self.fixed_id:int=10047
        self.name:str='Tombward Reaper'
        self.power:int=4
        self.live:int=4
        self.actual_power:int=4
        self.actual_live:int=4
        self.type_creature:str='Spirit Knight'
        self.type:str='Creature'
        self.mana_cost:str='3BB'
        self.color:str='black'
        self.type_card:str='Spirit Knight'
        self.rarity:str='Uncommon'
        self.content:str='When this creature dies, it deals {damage} damage to your opponent and you gain {heal} life.'
        self.image_path:str="cards/creature/Tombward Reaper/image.jpg"

    async def when_die(self,player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            await self.attact_to_object(opponent,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
