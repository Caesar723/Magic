from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Tidebreak_Drake(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': -1, 'toughness': 0, 'reduction': 1}
        self.fixed_id:int=10028
        self.name:str='Tidebreak Drake'
        self.power:int=3
        self.live:int=3
        self.actual_power:int=3
        self.actual_live:int=3
        self.type_creature:str='Drake'
        self.type:str='Creature'
        self.mana_cost:str='3U'
        self.color:str='blue'
        self.type_card:str='Drake'
        self.rarity:str='Uncommon'
        self.content:str='Flying. When this creature enters the battlefield, creatures your opponent controls get -{reduction}/-0 until end of turn.'
        self.image_path:str="cards/creature/Tidebreak Drake/image.jpg"
        self.flag_dict['flying']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(opponent.battlefield):
                buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
                buff.set_end_of_turn(player.room.active_player)
                target.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
