from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
import random
from game.type_cards.land import Land
from game.game_function_tool import select_object


class Rootbound_Guide(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'lands': 1}
        self.fixed_id:int=10091
        self.name:str='Rootbound Guide'
        self.power:int=1
        self.live:int=3
        self.actual_power:int=1
        self.actual_live:int=3
        self.type_creature:str='Elf Scout'
        self.type:str='Creature'
        self.mana_cost:str='2G'
        self.color:str='green'
        self.type_card:str='Elf Scout'
        self.rarity:str='Uncommon'
        self.content:str='When this creature enters the battlefield, put a random land from your library that can produce G into your hand, then shuffle.'
        self.image_path:str="cards/creature/Rootbound Guide/image.jpg"

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            pool=[card for card in player.library if isinstance(card,Land) and card.generate_mana().get("G",0)>0]
            for card in random.sample(pool,min(self.effect_params["lands"],len(pool))):
                player.remove_card(card,"library")
                player.append_card(card,"hand")
            random.shuffle(player.library)
        finally:
            player.action_store.end_record()
