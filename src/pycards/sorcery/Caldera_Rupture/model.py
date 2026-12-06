from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.game_function_tool import select_object


class Caldera_Rupture(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 5, 'player_damage': 4}
        self.fixed_id:int=10076
        self.name:str='Caldera Rupture'
        self.type:str='Sorcery'
        self.mana_cost:str='5RR'
        self.color:str='red'
        self.type_card:str='Sorcery'
        self.rarity:str='Rare'
        self.content:str='This spell deals {damage} damage to each creature and {player_damage} damage to each player.'
        self.image_path:str="cards/sorcery/Caldera Rupture/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield)+list(opponent.battlefield):
                await self.attact_to_object(target,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
            for target in (player,opponent):
                await self.attact_to_object(target,self.effect_params["player_damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
