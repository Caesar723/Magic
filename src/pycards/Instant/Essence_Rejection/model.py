from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant_Undo
from game.game_function_tool import select_object


class Essence_Rejection(Instant_Undo):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1}
        self.fixed_id:int=10031
        self.name:str='Essence Rejection'
        self.type:str='Instant'
        self.mana_cost:str='2UU'
        self.color:str='blue'
        self.type_card:str='Instant_Undo'
        self.rarity:str='Uncommon'
        self.content:str='Counter the creature spell on top of the stack. Draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/Instant/Essence Rejection/image.jpg"
        self.undo_range='Creature'

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if self.stack and self.stack[-1]["card"].type=="Creature" and not player.room.get_flag("attacker_defenders"):
                await self.undo_stack(player,opponent)
                player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
