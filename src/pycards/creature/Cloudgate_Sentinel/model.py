from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Cloudgate_Sentinel(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10096
        self.name:str='Cloudgate Sentinel'
        self.power:int=3
        self.live:int=4
        self.actual_power:int=3
        self.actual_live:int=4
        self.type_creature:str='Spirit Soldier'
        self.type:str='Creature'
        self.mana_cost:str='2WU'
        self.color:str='gold'
        self.type_card:str='Spirit Soldier'
        self.rarity:str='Common'
        self.content:str='Flying, vigilance.'
        self.image_path:str="cards/creature/Cloudgate Sentinel/image.jpg"
        self.flag_dict['flying']=True
        self.flag_dict['Vigilance']=True
