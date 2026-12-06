from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Skylance_Charger(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10101
        self.name:str='Skylance Charger'
        self.power:int=4
        self.live:int=4
        self.actual_power:int=4
        self.actual_live:int=4
        self.type_creature:str='Griffin Knight'
        self.type:str='Creature'
        self.mana_cost:str='3RW'
        self.color:str='red'
        self.type_card:str='Griffin Knight'
        self.rarity:str='Common'
        self.content:str='Flying, haste.'
        self.image_path:str="cards/creature/Skylance Charger/image.jpg"
        self.flag_dict['flying']=True
        self.flag_dict['haste']=True
