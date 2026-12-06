from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
import random
from game.game_function_tool import select_object


class Mournfield_Stalker(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'discard': 1}
        self.fixed_id:int=10049
        self.name:str='Mournfield Stalker'
        self.power:int=3
        self.live:int=3
        self.actual_power:int=3
        self.actual_live:int=3
        self.type_creature:str='Shade'
        self.type:str='Creature'
        self.mana_cost:str='3B'
        self.color:str='black'
        self.type_card:str='Shade'
        self.rarity:str='Uncommon'
        self.content:str='When this creature enters the battlefield, your opponent discards {discard_word} card{discard_plural} at random.'
        self.image_path:str="cards/creature/Mournfield Stalker/image.jpg"

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for card in random.sample(opponent.hand,min(self.effect_params["discard"],len(opponent.hand))):
                opponent.discard(card)
        finally:
            player.action_store.end_record()
