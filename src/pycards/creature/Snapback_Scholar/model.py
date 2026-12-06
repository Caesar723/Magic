from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
import random
from game.game_function_tool import select_object


class Snapback_Scholar(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1, 'discard': 1}
        self.fixed_id:int=10038
        self.name:str='Snapback Scholar'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Human Wizard'
        self.type:str='Creature'
        self.mana_cost:str='2U'
        self.color:str='blue'
        self.type_card:str='Human Wizard'
        self.rarity:str='Uncommon'
        self.content:str='Flash. When this creature enters the battlefield, draw {draw_word} card{draw_plural}, then discard {discard_word} card{discard_plural} at random.'
        self.image_path:str="cards/creature/Snapback Scholar/image.jpg"
        self.flag_dict['Flash']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
            for card in random.sample(player.hand,min(self.effect_params["discard"],len(player.hand))):
                player.discard(card)
        finally:
            player.action_store.end_record()
