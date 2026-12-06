from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Dawnwell_Angel(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'heal': 3}
        self.fixed_id:int=10018
        self.name:str='Dawnwell Angel'
        self.power:int=4
        self.live:int=5
        self.actual_power:int=4
        self.actual_live:int=5
        self.type_creature:str='Angel'
        self.type:str='Creature'
        self.mana_cost:str='4WW'
        self.color:str='gold'
        self.type_card:str='Angel'
        self.rarity:str='Uncommon'
        self.content:str='Flying, lifelink. When this creature enters the battlefield, you gain {heal} life.'
        self.image_path:str="cards/creature/Dawnwell Angel/image.jpg"
        self.flag_dict['flying']=True
        self.flag_dict['lifelink']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
