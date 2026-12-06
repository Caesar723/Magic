from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Cinderpath_Fighter(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10058
        self.name:str='Cinderpath Fighter'
        self.power:int=2
        self.live:int=2
        self.actual_power:int=2
        self.actual_live:int=2
        self.type_creature:str='Human Warrior'
        self.type:str='Creature'
        self.mana_cost:str='1R'
        self.color:str='red'
        self.type_card:str='Human Warrior'
        self.rarity:str='Common'
        self.content:str=''
        self.image_path:str="cards/creature/Cinderpath Fighter/image.jpg"
