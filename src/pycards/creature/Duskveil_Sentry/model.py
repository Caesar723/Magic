from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Duskveil_Sentry(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10048
        self.name:str='Duskveil Sentry'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Vampire Soldier'
        self.type:str='Creature'
        self.mana_cost:str='2B'
        self.color:str='black'
        self.type_card:str='Vampire Soldier'
        self.rarity:str='Common'
        self.content:str='Lifelink.'
        self.image_path:str="cards/creature/Duskveil Sentry/image.jpg"
        self.flag_dict['lifelink']=True
