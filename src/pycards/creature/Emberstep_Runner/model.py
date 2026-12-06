from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Emberstep_Runner(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10062
        self.name:str='Emberstep Runner'
        self.power:int=1
        self.live:int=1
        self.actual_power:int=1
        self.actual_live:int=1
        self.type_creature:str='Goblin Scout'
        self.type:str='Creature'
        self.mana_cost:str='R'
        self.color:str='red'
        self.type_card:str='Goblin Scout'
        self.rarity:str='Common'
        self.content:str='Haste.'
        self.image_path:str="cards/creature/Emberstep Runner/image.jpg"
        self.flag_dict['haste']=True
