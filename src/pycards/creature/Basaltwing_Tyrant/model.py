from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Basaltwing_Tyrant(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 2}
        self.fixed_id:int=10075
        self.name:str='Basaltwing Tyrant'
        self.power:int=5
        self.live:int=4
        self.actual_power:int=5
        self.actual_live:int=4
        self.type_creature:str='Dragon'
        self.type:str='Creature'
        self.mana_cost:str='4RR'
        self.color:str='red'
        self.type_card:str='Dragon'
        self.rarity:str='Rare'
        self.content:str='Flying, haste. When this creature enters the battlefield, it deals {damage} damage to each creature your opponent controls.'
        self.image_path:str="cards/creature/Basaltwing Tyrant/image.jpg"
        self.flag_dict['flying']=True
        self.flag_dict['haste']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(opponent.battlefield):
                await self.attact_to_object(target,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
