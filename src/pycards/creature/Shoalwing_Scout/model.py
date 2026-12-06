from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Shoalwing_Scout(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10024
        self.name:str='Shoalwing Scout'
        self.power:int=1
        self.live:int=2
        self.actual_power:int=1
        self.actual_live:int=2
        self.type_creature:str='Bird'
        self.type:str='Creature'
        self.mana_cost:str='U'
        self.color:str='blue'
        self.type_card:str='Bird'
        self.rarity:str='Common'
        self.content:str='Flying.'
        self.image_path:str="cards/creature/Shoalwing Scout/image.jpg"
        self.flag_dict['flying']=True
