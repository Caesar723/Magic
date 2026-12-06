from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
import random
from game.type_cards.land import Land
from game.game_function_tool import select_object


class Groundbreak_Ascent(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'lands': 1}
        self.fixed_id:int=10079
        self.name:str='Groundbreak Ascent'
        self.type:str='Sorcery'
        self.mana_cost:str='2G'
        self.color:str='green'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Put a random land from your library that can produce G onto the battlefield tapped, then shuffle.'
        self.image_path:str="cards/sorcery/Groundbreak Ascent/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            pool=[card for card in player.library if isinstance(card,Land) and card.generate_mana().get("G",0)>0]
            for card in random.sample(pool,min(self.effect_params["lands"],len(pool))):
                player.remove_card(card,"library")
                player.append_card(card,"land_area")
                card.tap()
            random.shuffle(player.library)
        finally:
            player.action_store.end_record()
