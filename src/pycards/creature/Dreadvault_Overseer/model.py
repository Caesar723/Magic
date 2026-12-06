from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
import random
from game.game_function_tool import select_object


class Dreadvault_Overseer(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'discard': 2}
        self.fixed_id:int=10052
        self.name:str='Dreadvault Overseer'
        self.power:int=5
        self.live:int=5
        self.actual_power:int=5
        self.actual_live:int=5
        self.type_creature:str='Demon'
        self.type:str='Creature'
        self.mana_cost:str='4BB'
        self.color:str='black'
        self.type_card:str='Demon'
        self.rarity:str='Rare'
        self.content:str='Flying. When this creature enters the battlefield, your opponent discards {discard_word} card{discard_plural} at random.'
        self.image_path:str="cards/creature/Dreadvault Overseer/image.jpg"
        self.flag_dict['flying']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for card in random.sample(opponent.hand,min(self.effect_params["discard"],len(opponent.hand))):
                opponent.discard(card)
        finally:
            player.action_store.end_record()
