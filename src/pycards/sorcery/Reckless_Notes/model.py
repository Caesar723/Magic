from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
import random
from game.game_function_tool import select_object


class Reckless_Notes(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 2, 'discard': 1}
        self.fixed_id:int=10060
        self.name:str='Reckless Notes'
        self.type:str='Sorcery'
        self.mana_cost:str='1R'
        self.color:str='red'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Draw {draw_word} card{draw_plural}, then discard {discard_word} card{discard_plural} at random.'
        self.image_path:str="cards/sorcery/Reckless Notes/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
            for card in random.sample(player.hand,min(self.effect_params["discard"],len(player.hand))):
                player.discard(card)
        finally:
            player.action_store.end_record()
