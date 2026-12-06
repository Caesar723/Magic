from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.game_function_tool import select_object


class Wakefin_Courier(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1}
        self.fixed_id:int=10026
        self.name:str='Wakefin Courier'
        self.power:int=2
        self.live:int=2
        self.actual_power:int=2
        self.actual_live:int=2
        self.type_creature:str='Drake'
        self.type:str='Creature'
        self.mana_cost:str='3U'
        self.color:str='blue'
        self.type_card:str='Drake'
        self.rarity:str='Uncommon'
        self.content:str='Flying. Whenever this creature deals combat damage to a player, draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/creature/Wakefin Courier/image.jpg"
        self.flag_dict['flying']=True

    async def when_harm_is_done(self,card:"Card",value:int,player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield:
                return
            await super().when_harm_is_done(card,value,player,opponent)
            if card is not opponent or player.room.attacker is not self or value<=0:
                return
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
