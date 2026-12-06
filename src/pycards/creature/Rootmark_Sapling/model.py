from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Rootmark_Sapling(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 1}
        self.fixed_id:int=10082
        self.name:str='Rootmark Sapling'
        self.power:int=1
        self.live:int=2
        self.actual_power:int=1
        self.actual_live:int=2
        self.type_creature:str='Treefolk'
        self.type:str='Creature'
        self.mana_cost:str='1G'
        self.color:str='green'
        self.type_card:str='Treefolk'
        self.rarity:str='Uncommon'
        self.content:str='Whenever you cast another creature spell, this creature gets +{power}/+{toughness} until it leaves the battlefield.'
        self.image_path:str="cards/creature/Rootmark Sapling/image.jpg"

    async def when_play_a_card(self,card:"Card",player:"Player"=None,opponent:"Player"=None):
        player.action_store.start_record()
        try:
            if self not in player.battlefield or card is self or card.player is not player or card.type!="Creature":
                return
            buff=StateBuff(self,self,self.effect_params["power"],self.effect_params["toughness"])
            self.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
