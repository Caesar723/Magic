from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Sparkcoil_Adept(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'damage': 1}
        self.fixed_id:int=10067
        self.name:str='Sparkcoil Adept'
        self.power:int=1
        self.live:int=3
        self.actual_power:int=1
        self.actual_live:int=3
        self.type_creature:str='Goblin Wizard'
        self.type:str='Creature'
        self.mana_cost:str='1R'
        self.color:str='red'
        self.type_card:str='Goblin Wizard'
        self.rarity:str='Uncommon'
        self.content:str='Whenever you cast an instant or sorcery spell, this creature deals {damage} damage to your opponent.'
        self.image_path:str="cards/creature/Sparkcoil Adept/image.jpg"

    async def when_play_a_card(self,card:"Card",player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield or card.player is not player or card.type not in ("Instant","Sorcery"):
                return
            await self.attact_to_object(opponent,self.effect_params["damage"],"rgba(219, 83, 58, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
