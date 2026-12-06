from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
import random
from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Roots_of_Return(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'min_mana': 4, 'heal': 4}
        self.fixed_id:int=10099
        self.name:str='Roots of Return'
        self.type:str='Sorcery'
        self.mana_cost:str='4BG'
        self.color:str='green'
        self.type_card:str='Sorcery'
        self.rarity:str='Rare'
        self.content:str='Return a random creature card with mana value {min_mana} or greater from your graveyard to the battlefield. You gain {heal} life.'
        self.image_path:str="cards/sorcery/Roots of Return/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            pool=[card for card in player.graveyard if isinstance(card,Creature) and sum(card.cost.values())>=self.effect_params["min_mana"]]
            if pool:
                old=random.choice(pool)
                fresh=old.copy_for_player(player)
                player.remove_card(old,"graveyard")
                player.append_card(fresh,"battlefield")
                prepared=await fresh.when_enter_battlefield(player,opponent)
                if prepared!="cancel":
                    await prepared()
            await self.cure_to_object(player,self.effect_params["heal"],"rgba(240, 226, 174, 0.9)","Missile_Hit")
        finally:
            player.action_store.end_record()
