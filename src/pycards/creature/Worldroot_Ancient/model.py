from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Worldroot_Ancient(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'heal': 5}
        self.fixed_id:int=10095
        self.name:str='Worldroot Ancient'
        self.power:int=8
        self.live:int=8
        self.actual_power:int=8
        self.actual_live:int=8
        self.type_creature:str='Elemental Beast'
        self.type:str='Creature'
        self.mana_cost:str='6GG'
        self.color:str='green'
        self.type_card:str='Elemental Beast'
        self.rarity:str='Rare'
        self.content:str='Trample. When this creature enters the battlefield, you gain {heal} life.'
        self.image_path:str="cards/creature/Worldroot Ancient/image.jpg"
        self.flag_dict['Trample']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
