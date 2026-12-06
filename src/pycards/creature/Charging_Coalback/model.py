from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Charging_Coalback(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10064
        self.name:str='Charging Coalback'
        self.power:int=3
        self.live:int=2
        self.actual_power:int=3
        self.actual_live:int=2
        self.type_creature:str='Boar'
        self.type:str='Creature'
        self.mana_cost:str='2R'
        self.color:str='red'
        self.type_card:str='Boar'
        self.rarity:str='Common'
        self.content:str='Haste.'
        self.image_path:str="cards/creature/Charging Coalback/image.jpg"
        self.flag_dict['haste']=True
