from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
import random
from game.game_function_tool import select_object


class Empty_the_Satchel(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'discard': 2}
        self.fixed_id:int=10050
        self.name:str='Empty the Satchel'
        self.type:str='Sorcery'
        self.mana_cost:str='2B'
        self.color:str='black'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Your opponent discards {discard_word} card{discard_plural} at random, or their whole hand if they have fewer.'
        self.image_path:str="cards/sorcery/Empty the Satchel/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for card in random.sample(opponent.hand,min(self.effect_params["discard"],len(opponent.hand))):
                opponent.discard(card)
        finally:
            player.action_store.end_record()
