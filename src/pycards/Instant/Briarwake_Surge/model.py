from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.instant import Instant
from game.buffs import StateBuff
from game.game_function_tool import select_object,check_select_valid


class Briarwake_Surge(Instant):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 2, 'toughness': 2}
        self.fixed_id:int=10078
        self.name:str='Briarwake Surge'
        self.type:str='Instant'
        self.mana_cost:str='G'
        self.color:str='green'
        self.type_card:str='Instant'
        self.rarity:str='Uncommon'
        self.content:str='Target creature gets +{power}/+{toughness} until end of turn.'
        self.image_path:str="cards/Instant/Briarwake Surge/image.jpg"

    @select_object('all_creatures',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            if not selected_object or not check_select_valid(player,selected_object[0],'all_creatures'):
                return
            target=selected_object[0]
            buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
            buff.set_end_of_turn(player.room.active_player)
            target.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
