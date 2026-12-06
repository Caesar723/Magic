from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Tideglass_Observer(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1}
        self.fixed_id:int=10020
        self.name:str='Tideglass Observer'
        self.power:int=1
        self.live:int=3
        self.actual_power:int=1
        self.actual_live:int=3
        self.type_creature:str='Merfolk Wizard'
        self.type:str='Creature'
        self.mana_cost:str='2U'
        self.color:str='blue'
        self.type_card:str='Merfolk Wizard'
        self.rarity:str='Uncommon'
        self.content:str='When this creature enters the battlefield, draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/creature/Tideglass Observer/image.jpg"

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
