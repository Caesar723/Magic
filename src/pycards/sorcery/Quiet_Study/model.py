from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.game_function_tool import select_object


class Quiet_Study(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 2}
        self.fixed_id:int=10022
        self.name:str='Quiet Study'
        self.type:str='Sorcery'
        self.mana_cost:str='2U'
        self.color:str='blue'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/sorcery/Quiet Study/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
