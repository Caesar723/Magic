from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Mossfield_Cub(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10077
        self.name:str='Mossfield Cub'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Beast'
        self.type:str='Creature'
        self.mana_cost:str='1G'
        self.color:str='green'
        self.type_card:str='Beast'
        self.rarity:str='Common'
        self.content:str=''
        self.image_path:str="cards/creature/Mossfield Cub/image.jpg"
