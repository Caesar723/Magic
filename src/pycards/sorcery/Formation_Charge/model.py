from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.sorcery import Sorcery
from game.buffs import StateBuff,KeyBuff
from game.game_function_tool import select_object


class Formation_Charge(Sorcery):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 2, 'toughness': 0}
        self.fixed_id:int=10008
        self.name:str='Formation Charge'
        self.type:str='Sorcery'
        self.mana_cost:str='2W'
        self.color:str='gold'
        self.type_card:str='Sorcery'
        self.rarity:str='Uncommon'
        self.content:str='Creatures you control get +{power}/+{toughness} and gain vigilance until end of turn.'
        self.image_path:str="cards/sorcery/Formation Charge/image.jpg"

    @select_object('',1)
    async def card_ability(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield):
                buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
                buff.set_end_of_turn(player.room.active_player)
                target.gain_buff(buff,self)
                buff=KeyBuff(self,target,"Vigilance")
                buff.set_end_of_turn(player.room.active_player)
                target.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
