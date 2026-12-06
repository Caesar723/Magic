from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Dawnfire_Marshal(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10100
        self.name:str='Dawnfire Marshal'
        self.power:int=3
        self.live:int=3
        self.actual_power:int=3
        self.actual_live:int=3
        self.type_creature:str='Human Soldier'
        self.type:str='Creature'
        self.mana_cost:str='1RW'
        self.color:str='red'
        self.type_card:str='Human Soldier'
        self.rarity:str='Common'
        self.content:str='Haste, vigilance.'
        self.image_path:str="cards/creature/Dawnfire Marshal/image.jpg"
        self.flag_dict['haste']=True
        self.flag_dict['Vigilance']=True
