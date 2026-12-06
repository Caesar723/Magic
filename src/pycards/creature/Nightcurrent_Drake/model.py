from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Nightcurrent_Drake(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10035
        self.name:str='Nightcurrent Drake'
        self.power:int=3
        self.live:int=2
        self.actual_power:int=3
        self.actual_live:int=2
        self.type_creature:str='Drake'
        self.type:str='Creature'
        self.mana_cost:str='2UU'
        self.color:str='blue'
        self.type_card:str='Drake'
        self.rarity:str='Common'
        self.content:str='Flying, flash.'
        self.image_path:str="cards/creature/Nightcurrent Drake/image.jpg"
        self.flag_dict['flying']=True
        self.flag_dict['Flash']=True
