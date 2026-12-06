from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.game_function_tool import select_object


class Restoring_Hymn(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'heal': 4, 'draw': 1}
        self.fixed_id:int=10004
        self.name:str='Restoring Hymn'
        self.type:str='Sorcery'
        self.mana_cost:str='2W'
        self.color:str='gold'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='You gain {heal} life. Draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/sorcery/Restoring Hymn/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
