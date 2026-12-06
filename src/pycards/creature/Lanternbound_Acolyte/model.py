from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Lanternbound_Acolyte(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10016
        self.name:str='Lanternbound Acolyte'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Human Cleric'
        self.type:str='Creature'
        self.mana_cost:str='2W'
        self.color:str='gold'
        self.type_card:str='Human Cleric'
        self.rarity:str='Common'
        self.content:str='Lifelink.'
        self.image_path:str="cards/creature/Lanternbound Acolyte/image.jpg"
        self.flag_dict['lifelink']=True
