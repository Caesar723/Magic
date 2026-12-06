from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Branching_Vigor(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 1}
        self.fixed_id:int=10085
        self.name:str='Branching Vigor'
        self.type:str='Sorcery'
        self.mana_cost:str='2GG'
        self.color:str='green'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Creatures you control get +{power}/+{toughness} until they leave the battlefield.'
        self.image_path:str="cards/sorcery/Branching Vigor/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield):
                buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
                target.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
