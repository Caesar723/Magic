from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant
from game.game_function_tool import select_object,check_select_valid


class Mistline_Recall(Instant):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10021
        self.name:str='Mistline Recall'
        self.type:str='Instant'
        self.mana_cost:str='1U'
        self.color:str='blue'
        self.type_card:str='Instant'
        self.rarity:str='Uncommon'
        self.content:str="Return target creature to its owner's hand."
        self.image_path:str="cards/Instant/Mistline Recall/image.jpg"

    @select_object('all_creatures',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if not selected_object or not check_select_valid(player,selected_object[0],'all_creatures'):
                return
            target=selected_object[0]
            owner=target.player
            owner.remove_card(target,"battlefield")
            owner.append_card(target.copy_for_player(owner),"hand")
        finally:
            player.action_store.end_record()
