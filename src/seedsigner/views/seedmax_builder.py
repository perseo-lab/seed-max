"""
Seed Max (0047): Tools > Seed builder.

* Instructions (0049, first in the menu): what is done here, privacy and paper, then the
  ways to make the bits from the best to the worst, and the fingerprint as the test of
  the words written down. Two twin D20 compared (von Neumann: fair bits if the two dice
  behave alike), two or three D6 summed and rolled twice, one coin flipped twice (fair
  bits whatever the dice or the coin), and the single D6, marked "Not advised".
* 12-word seed, 24-word seed: the entropy typed as bits made with dice or coins
  (gui/screens/seedmax_builder.SeedMaxBitsScreen). The words are shown with their index;
  "Load into session" asks once more, then the seed becomes the pending seed and the flow
  goes on to SeedSigner's SeedFinalizeView (fingerprint, optional passphrase, Done), as
  for a BIP-85 child (0045): RAM only, not added twice, the history is cleared so Back
  never leads to the words, and a flow left half-done is dropped.
* BIP-39 word list: look-up only.

No cryptography of its own: the checksum of the last word is SeedSigner's
`mnemonic_generation.calculate_checksum`, the wordlist is `Seed.get_wordlist()`, the
fingerprint is `Seed.get_fingerprint()`. Nothing random comes from the device. Bits and
words are never logged and never written anywhere.
"""
from gettext import gettext as _

from seedsigner.gui.components import SeedSignerIconConstants
from seedsigner.gui.screens import ButtonListScreen
from seedsigner.gui.screens.screen import ButtonOption
from seedsigner.models.settings_definition import SettingsConstants
from seedsigner.views.view import BackStackView, Destination, View


GUIDE_PAGES = [
    {
        "title": "Your seed, made by you",
        "demo": ("00101010011", "0339", "clerk"),
        "points": [
            "Dice or a coin choose every bit and you type it: 0 or 1. Never make bits up: your mind is predictable.",
            "11 bits make one word. Fill the 11 boxes, check them, then tap Next for the following word: 12 or 24 in all.",
            "The last word asks for fewer bits: the device completes it with the checksum.",
        ],
    },
    {
        "title": "Alone, and on paper",
        "points": [
            "Do it alone, in a secluded place, away from prying eyes and cameras. No phone, no photos.",
            "Write each word on paper as soon as its 11 bits are complete: numbered and in order.",
            "The device saves nothing: at power-off it forgets everything. Never digital: no photo, file, email or cloud.",
            "First test the seed (last page), then make the backup on metal.",
        ],
    },
    {
        "title": "Two D20 dice",
        "badge": ("Best", "best"),
        "lead": "Two twin D20, same make, two colours. Decide which colour comes first and never change it. Roll both together.",
        "rules": [
            ("First die higher", "0"),
            ("Second die higher", "1"),
            ("Equal", "no bit, roll again"),
        ],
        "points": [
            "Von Neumann's method (1951): comparing cancels the dice's flaws, if both behave alike.",
        ],
        "foot": "About 135 rolls for 12 words, twice as many for 24.",
    },
    {
        "title": "Two or three D6 dice",
        "badge": ("No D20?", "alt"),
        "lead": "Von Neumann again, with ordinary dice. Add them up: first sum. Roll again: second sum.",
        "rules": [
            ("First sum higher", "0"),
            ("Second sum higher", "1"),
            ("Equal sums", "no bit: two new sums"),
        ],
        "points": [
            "Two new sums for every bit. Two dice are enough; three give fewer equal sums. Always the same dice.",
        ],
        "foot": "12 words: about 141 pairs of sums with three dice, 144 with two.",
    },
    {
        "title": "A coin",
        "badge": ("Slow but sound", "alt"),
        "lead": "Von Neumann's method in its original form. Flip the coin twice.",
        "rules": [
            ("Heads, then tails", "1"),
            ("Tails, then heads", "0"),
            ("Two equal faces", "no bit: two new flips"),
        ],
        "points": [
            "It works even with a bent coin. Always the same coin, and two new flips for every bit.",
        ],
        "foot": "About 512 flips for 12 words, twice as many for 24.",
    },
    {
        "title": "A single D6",
        "badge": ("Not advised", "bad"),
        "lead": "The quickest way, and the worst: one roll, one bit.",
        "rules": [
            ("Odd: 1, 3, 5", "1"),
            ("Even: 2, 4, 6", "0"),
        ],
        "points": [
            "Why not: no die is perfect, and here every flaw goes straight into your seed without you noticing.",
            "The sums of D6 and the coin cancel any flaw; the two D20 do if they are alike.",
        ],
    },
    {
        "title": "The fingerprint: test your seed",
        "points": [
            "The fingerprint shown at the end: 8 characters computed from the seed. It identifies it practically without doubt and reveals nothing of the words.",
            "The test: note it, power off and on, enter the words from your sheet. Same fingerprint: the words are right.",
            "A passphrase changes the fingerprint: test with it too.",
            "Do it before the metal backup and before you receive any funds.",
        ],
    },
]


def _choice(selected, n: int):
    """ the index chosen, or None for anything that isn't one of the n entries shown """
    if isinstance(selected, int) and not isinstance(selected, bool) and 0 <= selected < n:
        return selected
    return None


def final_word(first_words: list, candidate: str) -> str:
    """
    The last word of the mnemonic that starts with `first_words` and whose last word
    carries the entropy bits of `candidate`: SeedSigner's own checksum calculation
    (the one behind "Calc 12th/24th word").
    """
    from seedsigner.helpers import mnemonic_generation
    mnemonic = mnemonic_generation.calculate_checksum(list(first_words) + [candidate])
    if list(mnemonic[:-1]) != list(first_words):
        raise ValueError("the first words changed")
    return mnemonic[-1]


class SeedMaxBuilderMenuView(View):
    GUIDE = ButtonOption("Instructions")
    TWELVE = ButtonOption("12-word seed", right_icon_name=SeedSignerIconConstants.CHEVRON_RIGHT)
    TWENTY_FOUR = ButtonOption("24-word seed", right_icon_name=SeedSignerIconConstants.CHEVRON_RIGHT)
    WORDLIST = ButtonOption("BIP-39 word list")

    def run(self):
        button_data = [self.GUIDE, self.TWELVE, self.TWENTY_FOUR, self.WORDLIST]
        selected = _choice(self.run_screen(
            ButtonListScreen,
            title=_("Seed builder"),
            is_button_text_centered=False,
            button_data=button_data,
        ), len(button_data))
        if selected is None:
            return Destination(BackStackView)

        choice = button_data[selected]
        if choice == self.GUIDE:
            return Destination(SeedMaxEntropyGuideView)
        if choice == self.WORDLIST:
            return Destination(SeedMaxWordListView)
        return Destination(SeedMaxBuilderBitsView, view_args={"word_count": 12 if choice == self.TWELVE else 24})


class SeedMaxBuilderBitsView(View):
    def __init__(self, word_count: int = 12):
        super().__init__()
        self.word_count = 24 if word_count == 24 else 12

    def run(self):
        from seedsigner.gui.screens import seedmax_builder as screens
        from seedsigner.models.seed import Seed
        from seedsigner.views.seed_views import SeedFinalizeView

        network = self.settings.get_value(SettingsConstants.SETTING__NETWORK)
        wordlist = Seed.get_wordlist()

        def fingerprint(words: list) -> str:
            return Seed(list(words)).get_fingerprint(network)

        try:
            result = self.run_screen(
                screens.SeedMaxBitsScreen,
                word_count=self.word_count,
                wordlist=wordlist,
                final_word_fn=final_word,
                fingerprint_fn=fingerprint,
            )
        finally:
            self.screen = None      # the screen holds the bits: don't keep it with the View, whatever happened

        if result == screens.DONE:
            # words shown and written down, nothing loaded: back to Seed builder
            return Destination(SeedMaxBuilderMenuView, clear_history=True)
        if not isinstance(result, list):
            return Destination(BackStackView)

        # "Load" on the confirmation. Checked once more before it becomes a seed: the
        # number of words, the wordlist, and (in Seed) the checksum
        # plain strings only, never converted (review of 0047)
        if len(result) != self.word_count or any(type(w) is not str or w not in wordlist for w in result):
            return Destination(BackStackView)
        words = list(result)
        try:
            seed = Seed(words)
        except Exception:
            # a wrong checksum: SeedSigner's Seed refuses it (the screen never returns one)
            return Destination(BackStackView)

        # A flow left half-done must not take over this seed, as in Tools and for a
        # BIP-85 child (review P2 of 0045)
        self.controller.resume_main_flow = None
        self.controller.address_explorer_data = None
        self.controller.unverified_address = None
        self.controller.storage.set_pending_seed(seed)
        return Destination(SeedFinalizeView, clear_history=True)


class SeedMaxWordListView(View):
    def run(self):
        from seedsigner.gui.screens import seedmax_builder as screens
        from seedsigner.models.seed import Seed
        self.run_screen(screens.SeedMaxWordListScreen, wordlist=Seed.get_wordlist())
        return Destination(BackStackView)


class SeedMaxEntropyGuideView(View):
    def run(self):
        from seedsigner.gui.screens import seedmax_builder as screens
        self.run_screen(screens.SeedMaxGuideScreen, pages=GUIDE_PAGES)
        return Destination(BackStackView)
