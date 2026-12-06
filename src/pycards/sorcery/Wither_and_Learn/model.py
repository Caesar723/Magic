from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.game_function_tool import select_object,check_select_valid


class Wither_and_Learn(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1}
        self.fixed_id:int=10051
        self.name:str='Wither and Learn'
        self.type:str='Sorcery'
        self.mana_cost:str='3BB'
        self.color:str='black'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Destroy target creature. Draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/sorcery/Wither and Learn/image.jpg"

    @select_object('all_creatures',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if not selected_object or not check_select_valid(player,selected_object[0],'all_creatures'):
                return
            target=selected_object[0]
            await self.destroy_object(target,"rgba(80, 0, 120, 0.9)","Missile_Hit")
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
