from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
import random
from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Recall_the_Buried(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'min_mana': 4}
        self.fixed_id:int=10055
        self.name:str='Recall the Buried'
        self.type:str='Sorcery'
        self.mana_cost:str='3BB'
        self.color:str='black'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Return a random creature card with mana value {min_mana} or greater from your graveyard to the battlefield.'
        self.image_path:str="cards/sorcery/Recall the Buried/image.jpg"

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
        finally:
            player.action_store.end_record()
