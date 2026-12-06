from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
import random
from game.game_function_tool import select_object


class Bonecache_Keeper(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={}
        self.fixed_id:int=10054
        self.name:str='Bonecache Keeper'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Skeleton Wizard'
        self.type:str='Creature'
        self.mana_cost:str='2B'
        self.color:str='black'
        self.type_card:str='Skeleton Wizard'
        self.rarity:str='Uncommon'
        self.content:str='When this creature enters the battlefield, return a random creature card from your graveyard to your hand.'
        self.image_path:str="cards/creature/Bonecache Keeper/image.jpg"

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            pool=[card for card in player.graveyard if isinstance(card,Creature)]
            if pool:
                old=random.choice(pool)
                player.remove_card(old,"graveyard")
                player.append_card(old.copy_for_player(player),"hand")
        finally:
            player.action_store.end_record()
