from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Nightfall_Revenant(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 2}
        self.fixed_id:int=10057
        self.name:str='Nightfall Revenant'
        self.power:int=6
        self.live:int=6
        self.actual_power:int=6
        self.actual_live:int=6
        self.type_creature:str='Spirit'
        self.type:str='Creature'
        self.mana_cost:str='5BB'
        self.color:str='black'
        self.type_card:str='Spirit'
        self.rarity:str='Rare'
        self.content:str='Flying. When this creature dies, draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/creature/Nightfall Revenant/image.jpg"
        self.flag_dict['flying']=True

    async def when_die(self,player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
