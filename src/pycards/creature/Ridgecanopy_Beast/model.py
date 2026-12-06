from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Ridgecanopy_Beast(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10084
        self.name:str='Ridgecanopy Beast'
        self.power:int=4
        self.live:int=4
        self.actual_power:int=4
        self.actual_live:int=4
        self.type_creature:str='Beast'
        self.type:str='Creature'
        self.mana_cost:str='3G'
        self.color:str='green'
        self.type_card:str='Beast'
        self.rarity:str='Common'
        self.content:str='Trample.'
        self.image_path:str="cards/creature/Ridgecanopy Beast/image.jpg"
        self.flag_dict['Trample']=True
