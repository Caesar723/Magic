from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.game_function_tool import select_object


class Cryptsoil_Survey(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'mill': 3, 'draw': 1}
        self.fixed_id:int=10053
        self.name:str='Cryptsoil Survey'
        self.type:str='Sorcery'
        self.mana_cost:str='1B'
        self.color:str='black'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Put the top {mill_word} card{mill_plural} of your library into your graveyard, then draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/sorcery/Cryptsoil Survey/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for card in list(player.library[:self.effect_params["mill"]]):
                player.remove_card(card,"library")
                player.append_card(card,"graveyard")
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
