"""One module per HUD Blueprint, each with ASSET, build() (layout, variables)
and graph() (Event Graph logic as T3D text).

BUILD_ORDER lists them so that every Blueprint is built after the ones it uses.
"""
from . import hud_actor, hud_root, menu_button, resource_pill, unlock_card

BUILD_ORDER = [resource_pill, menu_button, unlock_card, hud_root, hud_actor]

BY_NAME = {m.__name__.rsplit(".", 1)[1]: m for m in BUILD_ORDER}
