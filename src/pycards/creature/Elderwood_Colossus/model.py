from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Elderwood_Colossus(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10093
        self.name:str='Elderwood Colossus'
        self.power:int=6
        self.live:int=6
        self.actual_power:int=6
        self.actual_live:int=6
        self.type_creature:str='Treefolk'
        self.type:str='Creature'
        self.mana_cost:str='4GG'
        self.color:str='green'
        self.type_card:str='Treefolk'
        self.rarity:str='Common'
        self.content:str='Trample.'
        self.image_path:str="cards/creature/Elderwood Colossus/image.jpg"
        self.flag_dict['Trample']=True
