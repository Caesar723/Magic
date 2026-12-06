from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature


class Gatehold_Guard(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10010
        self.name:str='Gatehold Guard'
        self.power:int=1
        self.live:int=4
        self.actual_power:int=1
        self.actual_live:int=4
        self.type_creature:str='Human Soldier'
        self.type:str='Creature'
        self.mana_cost:str='1W'
        self.color:str='gold'
        self.type_card:str='Human Soldier'
        self.rarity:str='Common'
        self.content:str=''
        self.image_path:str="cards/creature/Gatehold Guard/image.jpg"
