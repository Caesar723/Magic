from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Deepwater_Warden(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10029
        self.name:str='Deepwater Warden'
        self.power:int=1
        self.live:int=5
        self.actual_power:int=1
        self.actual_live:int=5
        self.type_creature:str='Merfolk Soldier'
        self.type:str='Creature'
        self.mana_cost:str='2U'
        self.color:str='blue'
        self.type_card:str='Merfolk Soldier'
        self.rarity:str='Common'
        self.content:str=''
        self.image_path:str="cards/creature/Deepwater Warden/image.jpg"
