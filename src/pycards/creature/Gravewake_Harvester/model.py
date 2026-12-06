from __future__ import annotations
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from game.player import Player
    from game.card import Card

from game.type_cards.creature import Creature
from game.type_action import actions
from game.game_function_tool import select_object


class Gravewake_Harvester(Creature):
    evaluation_only=True

    def __init__(self,player) -> None:
        super().__init__(player)
        self.effect_params:dict={'draw': 1, 'life_loss': 1}
        self.fixed_id:int=10056
        self.name:str='Gravewake Harvester'
        self.power:int=5
        self.live:int=5
        self.actual_power:int=5
        self.actual_live:int=5
        self.type_creature:str='Zombie Giant'
        self.type:str='Creature'
        self.mana_cost:str='4BB'
        self.color:str='black'
        self.type_card:str='Zombie Giant'
        self.rarity:str='Uncommon'
        self.content:str='Lifelink. When this creature enters the battlefield, draw {draw_word} card{draw_plural} and you lose {life_loss} life.'
        self.image_path:str="cards/creature/Gravewake Harvester/image.jpg"
        self.flag_dict['lifelink']=True

    @select_object('',1)
    async def when_enter_battlefield(self,player:"Player"=None,opponent:"Player"=None,selected_object:tuple["Card"]=()):
        player.action_store.start_record()
        try:
            player.draw_card(self.effect_params["draw"])
            player.life-=self.effect_params["life_loss"]
            player.action_store.add_action(actions.Attack_To_Object(player,player,player,"rgba(80, 0, 120, 0.9)","Missile_Hit",[player.life]))
            await player.check_dead()
        finally:
            player.action_store.end_record()
