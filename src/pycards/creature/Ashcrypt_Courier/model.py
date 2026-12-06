from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Ashcrypt_Courier(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1}
        self.fixed_id:int=10043
        self.name:str='Ashcrypt Courier'
        self.power:int=2
        self.live:int=1
        self.actual_power:int=2
        self.actual_live:int=1
        self.type_creature:str='Skeleton Scout'
        self.type:str='Creature'
        self.mana_cost:str='1B'
        self.color:str='black'
        self.type_card:str='Skeleton Scout'
        self.rarity:str='Uncommon'
        self.content:str='When this creature dies, draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/creature/Ashcrypt Courier/image.jpg"

    async def when_die(self,player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
