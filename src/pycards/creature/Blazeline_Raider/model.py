from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Blazeline_Raider(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 2}
        self.fixed_id:int=10066
        self.name:str='Blazeline Raider'
        self.power:int=4
        self.live:int=2
        self.actual_power:int=4
        self.actual_live:int=2
        self.type_creature:str='Human Warrior'
        self.type:str='Creature'
        self.mana_cost:str='3R'
        self.color:str='red'
        self.type_card:str='Human Warrior'
        self.rarity:str='Uncommon'
        self.content:str='Haste. When this creature dies, it deals {damage} damage to your opponent.'
        self.image_path:str="cards/creature/Blazeline Raider/image.jpg"
        self.flag_dict['haste']=True

    async def when_die(self,player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            await self.attact_to_object(opponent,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
