"""
Seed Max (0040): the screens of the multisig coordinator (views/seedmax_multisig.py).
"""
from dataclasses import dataclass
from gettext import gettext as _
from typing import List

from seedsigner.gui.components import GUIConstants, IconTextLine, SeedMaxGroupedAddress, TextArea
from seedsigner.gui.screens.screen import ButtonListScreen


@dataclass
class SeedMaxMultisigReviewScreen(ButtonListScreen):
    """
    the policy, then the fingerprints of the keys: the ones of seeds on this Max apart from
    the scanned ones (review of 0040); button at the bottom
    """
    policy: str = None
    own_keys: List[str] = None
    scanned_keys: List[str] = None
    other_keys_label: str = None        # 0042: "Other keys" for an imported wallet

    def __post_init__(self):
        self.is_bottom_list = True
        super().__post_init__()

        self.components.append(IconTextLine(
            # TRANSLATOR_NOTE: Label for the multisig wallet's signing policy (e.g. 2-of-3)
            label_text=_("Policy"),
            value_text=self.policy,
            font_size=20,
            screen_y=self.top_nav.height,
            is_text_centered=True,
        ))
        for label, keys in ((_("Keys of seeds on this Max"), self.own_keys), (self.other_keys_label or _("Scanned keys"), self.scanned_keys)):
            if not keys:
                continue
            self.components.append(IconTextLine(
                label_text=label,
                value_text=" ".join(keys),
                font_size=22,
                font_name=GUIConstants.FIXED_WIDTH_EMPHASIS_FONT_NAME,
                screen_y=self.components[-1].screen_y + self.components[-1].height + 2 * GUIConstants.COMPONENT_PADDING,
                is_text_centered=True,
                auto_line_break=True,
            ))



@dataclass
class SeedMaxMultisigCheckScreen(ButtonListScreen):
    """ an address, whole, in groups of 4, with a line of text under it; buttons at the bottom """
    address: str = None
    text: str = None

    def __post_init__(self):
        self.is_bottom_list = True
        super().__post_init__()

        self.components.append(SeedMaxGroupedAddress(
            screen_y=self.top_nav.height,
            address=self.address,
        ))
        self.components.append(TextArea(
            text=self.text,
            font_size=GUIConstants.get_body_font_size() - 2,
            screen_y=self.components[-1].screen_y + self.components[-1].height + GUIConstants.COMPONENT_PADDING,
        ))



from seedsigner.gui.screens.screen import DireWarningScreen as _DireWarningScreen


@dataclass
class SeedMaxSameParentWarningScreen(_DireWarningScreen):
    """
    Seed Max (0045, review P1): two keys of a multisig wallet from one BIP-85 seed. The
    second button ("Use anyway") must be held down; the first ("Choose another key") is
    a tap.
    """
    def button_requires_hold(self, index: int) -> bool:
        return index == 1
