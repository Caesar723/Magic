from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Skygate_Protector(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10014
        self.name:str='Skygate Protector'
        self.power:int=4
        self.live:int=5
        self.actual_power:int=4
        self.actual_live:int=5
        self.type_creature:str='Angel'
        self.type:str='Creature'
        self.mana_cost:str='4WW'
        self.color:str='gold'
        self.type_card:str='Angel'
        self.rarity:str='Common'
        self.content:str='Flying, vigilance.'
        self.image_path:str="cards/creature/Skygate Protector/image.jpg"
        self.flag_dict['flying']=True
        self.flag_dict['Vigilance']=True
