from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Sanctuary_Keeper(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'life_threshold': 12, 'heal': 2}
        self.fixed_id:int=10017
        self.name:str='Sanctuary Keeper'
        self.power:int=2
        self.live:int=5
        self.actual_power:int=2
        self.actual_live:int=5
        self.type_creature:str='Human Cleric'
        self.type:str='Creature'
        self.mana_cost:str='3W'
        self.color:str='gold'
        self.type_card:str='Human Cleric'
        self.rarity:str='Uncommon'
        self.content:str='At the beginning of your turn, if you have {life_threshold} or less life, you gain {heal} life.'
        self.image_path:str="cards/creature/Sanctuary Keeper/image.jpg"

    async def when_start_turn(self,player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield:
                return
            if player.life<=self.effect_params["life_threshold"]:
                await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
