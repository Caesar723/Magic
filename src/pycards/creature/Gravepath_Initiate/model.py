from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Gravepath_Initiate(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10039
        self.name:str='Gravepath Initiate'
        self.power:int=2
        self.live:int=2
        self.actual_power:int=2
        self.actual_live:int=2
        self.type_creature:str='Human Warlock'
        self.type:str='Creature'
        self.mana_cost:str='1B'
        self.color:str='black'
        self.type_card:str='Human Warlock'
        self.rarity:str='Common'
        self.content:str=''
        self.image_path:str="cards/creature/Gravepath Initiate/image.jpg"
