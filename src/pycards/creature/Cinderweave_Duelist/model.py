from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Cinderweave_Duelist(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 2, 'toughness': 0}
        self.fixed_id:int=10068
        self.name:str='Cinderweave Duelist'
        self.power:int=2
        self.live:int=3
        self.actual_power:int=2
        self.actual_live:int=3
        self.type_creature:str='Human Warrior'
        self.type:str='Creature'
        self.mana_cost:str='2R'
        self.color:str='red'
        self.type_card:str='Human Warrior'
        self.rarity:str='Uncommon'
        self.content:str='Whenever you cast an instant or sorcery spell, this creature gets +{power}/+{toughness} until end of turn.'
        self.image_path:str="cards/creature/Cinderweave Duelist/image.jpg"

    async def when_play_a_card(self,card:"Card",player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield or card.player is not player or card.type not in ("Instant","Sorcery"):
                return
            buff=StateBuff(self,self,self.effect_params["power"],self.effect_params["toughness"])
            buff.set_end_of_turn(player.room.active_player)
            self.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
