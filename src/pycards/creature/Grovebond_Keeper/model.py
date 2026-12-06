from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.buffs import StateBuff
from game.game_function_tool import select_object


class Grovebond_Keeper(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'power': 1, 'toughness': 0}
        self.fixed_id:int=10083
        self.name:str='Grovebond Keeper'
        self.power:int=2
        self.live:int=2
        self.actual_power:int=2
        self.actual_live:int=2
        self.type_creature:str='Elf Druid'
        self.type:str='Creature'
        self.mana_cost:str='2G'
        self.color:str='green'
        self.type_card:str='Elf Druid'
        self.rarity:str='Uncommon'
        self.content:str='When this creature enters the battlefield, other creatures you control get +{power}/+{toughness} until they leave the battlefield.'
        self.image_path:str="cards/creature/Grovebond Keeper/image.jpg"

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            for target in list(player.battlefield):
                if target is self:
                    continue
                buff=StateBuff(self,target,self.effect_params["power"],self.effect_params["toughness"])
                target.gain_buff(buff,self)
        finally:
            player.action_store.end_record()
