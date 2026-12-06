from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.game_function_tool import select_object


class Returning_Tide(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10032
        self.name:str='Returning Tide'
        self.type:str='Sorcery'
        self.mana_cost:str='4UU'
        self.color:str='blue'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str="Return all creatures to their owners' hands."
        self.image_path:str="cards/sorcery/Returning Tide/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield)+list(opponent.battlefield):
                owner=target.player
                owner.remove_card(target,"battlefield")
                owner.append_card(target.copy_for_player(owner),"hand")
        finally:
            player.action_store.end_record()
