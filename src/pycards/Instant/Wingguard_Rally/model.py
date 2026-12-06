from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Wingguard_Rally(Instant):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 1, 'draw': 1}
        self.fixed_id:int=10097
        self.name:str='Wingguard Rally'
        self.type:str='Instant'
        self.mana_cost:str='2WU'
        self.color:str='gold'
        self.type_card:str='Instant'
        self.rarity:str='Rare'
        self.content:str='Untap all creatures you control with flying. They get +{power}/+{toughness} until end of turn. Draw {draw_word} card{draw_plural}.'
        self.image_path:str="cards/Instant/Wingguard Rally/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield):
                if target.get_flag("flying"):
                    target.untap()
                    buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
                    buff.set_end_of_turn(player.room.active_player)
                    target.gain_buff(buff,self)
            player.draw_card(self.effect_params["draw"])
        finally:
            player.action_store.end_record()
