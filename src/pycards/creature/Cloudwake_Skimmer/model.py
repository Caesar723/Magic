from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Cloudwake_Skimmer(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10025
        self.name:str='Cloudwake Skimmer'
        self.power:int=2
        self.live:int=1
        self.actual_power:int=2
        self.actual_live:int=1
        self.type_creature:str='Elemental Bird'
        self.type:str='Creature'
        self.mana_cost:str='1U'
        self.color:str='blue'
        self.type_card:str='Elemental Bird'
        self.rarity:str='Common'
        self.content:str='Flying.'
        self.image_path:str="cards/creature/Cloudwake Skimmer/image.jpg"
        self.flag_dict['flying']=True
