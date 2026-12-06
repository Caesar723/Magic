from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Bannerline_Recruit(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10005
        self.name:str='Bannerline Recruit'
        self.power:int=2
        self.live:int=1
        self.actual_power:int=2
        self.actual_live:int=1
        self.type_creature:str='Human Soldier'
        self.type:str='Creature'
        self.mana_cost:str='W'
        self.color:str='gold'
        self.type_card:str='Human Soldier'
        self.rarity:str='Common'
        self.content:str=''
        self.image_path:str="cards/creature/Bannerline Recruit/image.jpg"
