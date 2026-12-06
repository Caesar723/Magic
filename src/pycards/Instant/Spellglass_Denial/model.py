from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant_Undo
from game.game_function_tool import select_object


class Spellglass_Denial(Instant_Undo):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10030
        self.name:str='Spellglass Denial'
        self.type:str='Instant'
        self.mana_cost:str='1UU'
        self.color:str='blue'
        self.type_card:str='Instant_Undo'
        self.rarity:str='Uncommon'
        self.content:str='Counter the instant or sorcery spell on top of the stack.'
        self.image_path:str="cards/Instant/Spellglass Denial/image.jpg"
        self.undo_range='Instant|Sorcery'

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if self.stack and self.stack[-1]["card"].type in ("Instant","Sorcery"):
                await self.undo_stack(player,opponent)
        finally:
            player.action_store.end_record()
