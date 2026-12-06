from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Canopybreak_Behemoth(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 2}
        self.fixed_id:int=10094
        self.name:str='Canopybreak Behemoth'
        self.power:int=6
        self.live:int=7
        self.actual_power:int=6
        self.actual_live:int=7
        self.type_creature:str='Beast'
        self.type:str='Creature'
        self.mana_cost:str='5GG'
        self.color:str='green'
        self.type_card:str='Beast'
        self.rarity:str='Rare'
        self.content:str='Trample, reach. When this creature enters the battlefield, draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/creature/Canopybreak Behemoth/image.jpg"
        self.flag_dict['Trample']=True
        self.flag_dict['reach']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
