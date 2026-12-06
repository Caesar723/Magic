from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant
from game.game_function_tool import select_object,check_select_valid


class Towering_Rebuttal(Instant):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10090
        self.name:str='Towering Rebuttal'
        self.type:str='Instant'
        self.mana_cost:str='2G'
        self.color:str='green'
        self.type_card:str='Instant'
        self.rarity:str='Uncommon'
        self.content:str='This spell deals damage to target creature your opponent controls equal to the greatest current power among creatures you control, or zero if you control none.'
        self.image_path:str="cards/Instant/Towering Rebuttal/image.jpg"

    @select_object('opponent_creatures',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if not selected_object or not check_select_valid(player,selected_object[0],'opponent_creatures'):
                return
            target=selected_object[0]
            power=max((max(0,card.state[0]) for card in player.battlefield),default=0)
            await self.attact_to_object(target,power,"rgba(82, 152, 76, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
