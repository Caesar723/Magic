from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Canopyline_Archer(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10086
        self.name:str='Canopyline Archer'
        self.power:int=2
        self.live:int=4
        self.actual_power:int=2
        self.actual_live:int=4
        self.type_creature:str='Elf Archer'
        self.type:str='Creature'
        self.mana_cost:str='2G'
        self.color:str='green'
        self.type_card:str='Elf Archer'
        self.rarity:str='Common'
        self.content:str='Reach.'
        self.image_path:str="cards/creature/Canopyline Archer/image.jpg"
        self.flag_dict['reach']=True
