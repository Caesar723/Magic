from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Thicket_Ambusher(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10087
        self.name:str='Thicket Ambusher'
        self.power:int=4
        self.live:int=5
        self.actual_power:int=4
        self.actual_live:int=5
        self.type_creature:str='Spider'
        self.type:str='Creature'
        self.mana_cost:str='3GG'
        self.color:str='green'
        self.type_card:str='Spider'
        self.rarity:str='Common'
        self.content:str='Flash, reach.'
        self.image_path:str="cards/creature/Thicket Ambusher/image.jpg"
        self.flag_dict['Flash']=True
        self.flag_dict['reach']=True
