from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant
from game.game_function_tool import select_object,check_select_valid


class Forked_Cinder(Instant):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 3, 'draw': 1}
        self.fixed_id:int=10070
        self.name:str='Forked Cinder'
        self.type:str='Instant'
        self.mana_cost:str='2R'
        self.color:str='red'
        self.type_card:str='Instant'
        self.rarity:str='Uncommon'
        self.content:str='This spell deals {damage} damage to target creature or player. Draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/Instant/Forked Cinder/image.jpg"

    @select_object('all_roles',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if not selected_object or not check_select_valid(player,selected_object[0],'all_roles'):
                return
            target=selected_object[0]
            await self.attact_to_object(target,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
