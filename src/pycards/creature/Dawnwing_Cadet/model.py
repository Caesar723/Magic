from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Dawnwing_Cadet(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10007
        self.name:str='Dawnwing Cadet'
        self.power:int=2
        self.live:int=2
        self.actual_power:int=2
        self.actual_live:int=2
        self.type_creature:str='Bird Soldier'
        self.type:str='Creature'
        self.mana_cost:str='2W'
        self.color:str='gold'
        self.type_card:str='Bird Soldier'
        self.rarity:str='Common'
        self.content:str='Flying.'
        self.image_path:str="cards/creature/Dawnwing Cadet/image.jpg"
        self.flag_dict['flying']=True
