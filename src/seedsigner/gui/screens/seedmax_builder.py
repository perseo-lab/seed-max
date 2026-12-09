"""
Seed Max (0047): Seed builder. A seed made from entropy produced by hand
(dice, coins) and typed in as bits, 11 per word, plus the BIP-39 word list to look up and the
instructions.

Three screens, all for the 480x320 Max:

* SeedMaxBitsScreen: the bits of each word (first bit = most significant), then the review
  of all the words with their index, then "Load into session?".
  - Words 1..N-1: 11 bits each. Last word: 7 bits (12 words) or 3 bits (24 words) from the
    user; the checksum bits are computed and shown in dashed boxes, never typed.
  - The bit -> word map is the plain BIP-39 one (index 0000-2047 in the wordlist): it can
    be checked by hand against a printed list. The checksum comes from `final_word_fn`,
    which the View binds to SeedSigner's own `mnemonic_generation.calculate_checksum`; what
    comes back is checked again here (a wordlist word whose first bits are the user's).
  - Nothing random comes from the device. All bits equal (all 0 or all 1) is refused:
    "Load into session" stays off.
  - `display()` returns the list of words (only after Load on the confirmation), DONE, or
    RET_CODE__BACK_BUTTON. Bits and words live in this object only: RAM, never logged.
  - Back with bits typed asks "Leave? The bits will be lost" first, and "Done" on the
    review asks "Leave? The words will not be loaded" (reviews of 0047: one tap must
    not throw away 128 dice rolls).
* SeedMaxWordListScreen: the 2048 words by prefix (A-Z) or from an index (0-2047), each
  with its index and its 11 bits. Read-only: returns RET_CODE__BACK_BUTTON only.
* SeedMaxGuideScreen: the instructions, pages with Previous / Next. A page is a dict:
  "title", and any of "badge" (label, kind), "demo" (11 bits, index, word: the example
  drawn on the first page), "lead" (a sentence), "rules" (outcome -> bit, in a box),
  "points" (bulleted lines), "foot" (one muted line).

Taps only (the Max has no joystick). Every button is hit-tested on its drawn rect plus a
small margin (3 px); "0" and "1" are 28 px apart and the buttons of the review, of the
confirmation and of "Leave?" at least 26 px: with the margins, 19 px or more in between
have no effect (measured in the second review: Done / Load into session 19, "0" / "1" 21,
Cancel / Load 21, Stay / Leave 33). "Delete" and "Next" are 12 px from "0" and "1".

Review of 0047 (two reviewers): the screen changes inside one `display()`
(bits, review pages, confirmation, "Leave?"), where SeedSigner Max's input guard did not
run; a second tap on "Review" fell on "Done" and the bits were gone. Now:
* every change of what the buttons mean starts the input guard again, exactly as a new
  screen does (`begin_screen` / `mark_screen_shown`: 400 ms, then until the finger is
  lifted). Typing a bit doesn't, or typing would be slow;
* and the layout no longer relies on it: nothing of the review is under "Review"; the
  spot of "Load into session" is "Cancel" on the confirmation; "Load" has a spot of its
  own; "Leave?" has its buttons where the bits screen has no key, and Back there stays.
"""
from dataclasses import dataclass
from gettext import gettext as _

from embit import bip39

from seedsigner.gui.components import Fonts, GUIConstants, TopNav
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON, BaseTopNavScreen
from seedsigner.gui.screens.seedmax_words import (BAR_Y, OFF_FILL, OFF_TEXT, PAD, PANEL, STATUS_Y, W,
                                                    cell_rect, grid, inside)
from seedsigner.hardware.buttons import HardwareButtonsConstants
from seedsigner.hardware.touch import TouchEvent

DONE = "done"
_STAY = object()

BITS_PER_WORD = 11
WORDS_PER_PAGE = 12

# ---- bits ------------------------------------------------------------------------------
CELL_W, CELL_H, CELL_GAP, GROUP_EXTRA, CELLS_TOP = 34, 46, 4, 10, 68
CAPTION_Y, RESULT_Y = 130, 174
KEY_DELETE = (PAD, 228, 92, 312)
KEY_ZERO = (104, 228, 226, 312)
KEY_ONE = (254, 228, 376, 312)
KEY_NEXT = (388, 228, W - PAD, 312)

# ---- review and confirmation ---------------------------------------------------------------
# The right end of this row (x 388-472) is where "Review" is on the bits screen: the
# review has nothing there, the confirmation has "Load", reached only from MAIN_BUTTON
SIDE_BUTTON = (PAD, 262, 148, 312)       # Done (last page only)
MAIN_BUTTON = (174, 262, 360, 312)       # Load into session / Next: words 13-24 / (confirmation) Cancel
CONFIRM_LOAD = (388, 262, W - PAD, 312)  # (confirmation) Load

# ---- "Leave?" (Back with bits typed, Done on the review): where neither the bits screen
# ---- nor the review has a button ---------------------------------------------------------
LEAVE_STAY = (PAD, 150, 300, 206)
LEAVE_GO = (340, 150, W - PAD, 206)

# ---- word list ---------------------------------------------------------------------------
FIELD = (PAD, 54, 328, 90)
MODE_AZ = (336, 54, 400, 90)
MODE_NUM = (408, 54, W - PAD, 90)
ROWS_TOP, ROW_H, ROW_STEP, ROWS_SHOWN = 96, 30, 33, 3
ROW_RIGHT = 416
PAGE_UP = (424, 96, W - PAD, 142)
PAGE_DOWN = (424, 146, W - PAD, 192)
AZ_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm")
AZ_TOP, AZ_KEY_W, AZ_KEY_H, AZ_GAP, AZ_DELETE_W = 200, 42, 34, 4, 68
NUM_ROWS = ("12345", "67890")
NUM_TOP, NUM_KEY_W, NUM_KEY_H, NUM_GAP = 200, 70, 52, 6
DELETE = "delete"

# ---- guide ---------------------------------------------------------------------------------
GUIDE_HEAD_Y, GUIDE_TOP, GUIDE_BOTTOM = 66, 86, 262
GUIDE_FONT, GUIDE_LINE, GUIDE_PARA = 15, 19, 5
GUIDE_TEXT_X = PAD + 18
GUIDE_RULE_H, GUIDE_MUTED, GUIDE_DEMO_H = 19, "#9FB3C8", 24
GUIDE_PREV = (PAD, 268, 160, 312)
GUIDE_NEXT = (180, 268, W - PAD, 312)


def bits_of(index: int) -> str:
    """ the 11 bits of a wordlist index, most significant first """
    return format(index, "011b")


def user_bits_of_last_word(word_count: int) -> int:
    """ 12 words: 128 bits = 11 x 11 + 7; 24 words: 256 bits = 23 x 11 + 3 """
    return 7 if word_count == 12 else 3


def bit_rect(i: int) -> tuple:
    """ box of bit i (0-10), in groups of 4-4-3 """
    width = BITS_PER_WORD * CELL_W + (BITS_PER_WORD - 1) * CELL_GAP + 2 * GROUP_EXTRA
    x = (W - width) // 2 + i * (CELL_W + CELL_GAP) + (GROUP_EXTRA if i >= 4 else 0) + (GROUP_EXTRA if i >= 8 else 0)
    return (x, CELLS_TOP, x + CELL_W, CELLS_TOP + CELL_H)


class SeedBits:
    """
    The bits typed so far: no drawing, no hardware. `done` holds the 11 bits of each
    completed word (never the last one); `cur` the bits typed for the current word (for
    the last word: only the user's 7 or 3).
    """
    def __init__(self, word_count: int, wordlist: list, final_word_fn):
        if word_count not in (12, 24):
            raise ValueError("12 or 24 words")
        if len(wordlist) != 2048:
            raise ValueError("a BIP-39 wordlist has 2048 words")
        self.word_count = word_count
        self.wordlist = list(wordlist)
        self.final_word_fn = final_word_fn
        self.done = []
        self.cur = ""
        self._final = (None, None)      # (key, word): the last word for these exact bits

    @property
    def index(self) -> int:
        """ position of the word being typed, 0-based """
        return len(self.done)

    @property
    def is_last(self) -> bool:
        return self.index == self.word_count - 1

    @property
    def needed(self) -> int:
        return user_bits_of_last_word(self.word_count) if self.is_last else BITS_PER_WORD

    @property
    def complete(self) -> bool:
        return len(self.cur) == self.needed

    def add(self, bit: str) -> bool:
        if bit not in ("0", "1") or len(self.cur) >= self.needed:
            return False
        self.cur += bit
        return True

    def can_delete(self) -> bool:
        return bool(self.cur or self.done)

    def delete(self) -> bool:
        """ the last bit; on an empty word, back to the previous word with its 11 bits """
        if self.cur:
            self.cur = self.cur[:-1]
            return True
        if self.done:
            self.cur = self.done.pop()
            return True
        return False

    def advance(self) -> bool:
        """ words 1..N-1 only: the 11 bits are kept and the next word starts """
        if self.is_last or not self.complete:
            return False
        self.done.append(self.cur)
        self.cur = ""
        return True

    def first_words(self) -> list:
        return [self.wordlist[int(b, 2)] for b in self.done]

    def final_word(self):
        """
        The last word for the user's bits, or None (not the last word, bits missing, or
        an answer that isn't a wordlist word starting with exactly those bits).
        """
        if not self.is_last or not self.complete:
            return None
        key = (tuple(self.done), self.cur)
        if self._final[0] != key:
            pad = BITS_PER_WORD - len(self.cur)
            candidate = self.wordlist[int(self.cur + "0" * pad, 2)]
            word = None
            try:
                answer = self.final_word_fn(self.first_words(), candidate)
                # a plain str only (review of 0047: a subclass could read as one word and
                # convert to another), and what is kept is the wordlist's own string
                if type(answer) is str and answer in self.wordlist \
                        and bits_of(self.wordlist.index(answer)).startswith(self.cur):
                    word = self.wordlist[self.wordlist.index(answer)]
            except Exception:
                word = None
            self._final = (key, word)
        return self._final[1]

    def shown_bits(self) -> str:
        """ what the 11 boxes show: the bits typed, plus the checksum once the last word is complete """
        word = self.final_word()
        if word is not None:
            return bits_of(self.wordlist.index(word))
        return self.cur

    def current_index(self):
        """ wordlist index of the word being typed once its 11 bits are known, else None """
        shown = self.shown_bits()
        return int(shown, 2) if len(shown) == BITS_PER_WORD else None

    def words(self):
        """ the whole mnemonic once the last word is complete, else None """
        last = self.final_word()
        if last is None:
            return None
        return self.first_words() + [last]

    def entropy_bits(self) -> str:
        return "".join(self.done) + self.cur

    def weak(self) -> bool:
        """ every bit equal: the only thing the device can tell about the user's entropy """
        bits = self.entropy_bits()
        return bool(bits) and len(set(bits)) == 1


@dataclass
class _SeedMaxTapScreen(BaseTopNavScreen):
    """ a screen driven by taps: `action_at(x, y)` names the tap, `apply(action)` does it """

    def __post_init__(self):
        super().__post_init__()
        self.pending = None
        self._title_text = None
        self.rearm_guard = False    # set by apply() when the buttons change meaning

    def font(self, size, bold=True, mono=False):
        if mono:
            return Fonts.get_font("Inconsolata-SemiBold" if bold else "Inconsolata-Regular", size)
        return Fonts.get_font("OpenSans-SemiBold" if bold else "OpenSans-Regular", size)

    def fit(self, text, size, width, bold=True, mono=False, minimum=10):
        f = self.font(size, bold, mono)
        while size > minimum and self.image_draw.textlength(text, font=f) > width:
            size -= 1
            f = self.font(size, bold, mono)
        return f

    def set_title(self, text):
        if text == self._title_text:
            return
        old = self.top_nav
        self.top_nav = TopNav(text=text, font_size=self.title_font_size, width=self.canvas_width,
                              height=GUIConstants.TOP_NAV_HEIGHT, show_back_button=True,
                              show_power_button=False)
        self.components[self.components.index(old)] = self.top_nav
        self._title_text = text

    def button(self, rect, label, kind="on", size=18, mono=False):
        d = self.image_draw
        if kind == "primary":
            d.rounded_rectangle(rect, radius=6, fill=GUIConstants.ACCENT_COLOR)
            color = GUIConstants.BACKGROUND_COLOR
        elif kind == "off":
            d.rounded_rectangle(rect, radius=6, fill=OFF_FILL, outline=GUIConstants.INACTIVE_COLOR)
            color = OFF_TEXT
        else:
            d.rounded_rectangle(rect, radius=6, fill=GUIConstants.BUTTON_BACKGROUND_COLOR,
                                outline=GUIConstants.ACCENT_COLOR, width=1)
            color = GUIConstants.BODY_FONT_COLOR
        f = self.fit(label, size, rect[2] - rect[0] - 8, mono=mono)
        d.text(((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2), label, fill=color, font=f, anchor="mm")

    def action_at(self, x, y):
        raise NotImplementedError

    def apply(self, action):
        raise NotImplementedError

    def after_render(self) -> bool:
        """ slow work that must not delay a frame; True to draw again """
        return False

    def handle_touch(self, event: TouchEvent):
        if not event.is_tap:
            return None
        action = self.action_at(event.x, event.y)
        if action is None:
            return None
        self.pending = action
        return HardwareButtonsConstants.KEY_PRESS

    def _run(self):
        while True:
            code = self.hw_inputs.wait_for(HardwareButtonsConstants.ALL_KEYS)
            action, self.pending = self.pending, None
            if code != HardwareButtonsConstants.KEY_PRESS or action is None:
                continue
            if not isinstance(action, tuple) or not action:
                continue
            result = self.apply(action)
            if result is not _STAY:
                return result
            rearm, self.rearm_guard = self.rearm_guard, False
            if rearm:
                # as for a new screen: the tap that brought us here, its bounce or a
                # second tap of a double tap must not act on the new buttons
                self.hw_inputs.begin_screen(touch_handler=self.handle_touch)
            with self.renderer.lock:
                self._render()
                self.renderer.show_image()
            if self.after_render():
                with self.renderer.lock:
                    self._render()
                    self.renderer.show_image()
            if rearm:
                self.hw_inputs.mark_screen_shown()


@dataclass
class SeedMaxBitsScreen(_SeedMaxTapScreen):
    word_count: int = 12
    wordlist: list = None
    final_word_fn: object = None      # (first N-1 words, candidate last word) -> last word with its checksum
    fingerprint_fn: object = None     # (words) -> fingerprint, or None

    def __post_init__(self):
        self.title = self.bits_title(0)
        super().__post_init__()
        self.words_set = frozenset(self.wordlist)
        self.bits = SeedBits(self.word_count, self.wordlist, self.final_word_fn)
        self.mode = "bits"
        self.leave_from = "bits"    # where "Leave?" was asked from, and where "Stay" goes back to
        self.page = 0
        self.mnemonic = None
        self.fingerprint = None
        self.fingerprint_for = None

    # ------------------------------------------------------------------------------- state
    def bits_title(self, index: int) -> str:
        return _("Word {n} of {total}").format(n=index + 1, total=self.word_count)

    @property
    def pages(self) -> int:
        return self.word_count // WORDS_PER_PAGE

    @property
    def on_last_page(self) -> bool:
        return self.page == self.pages - 1

    def page_words(self) -> list:
        """ [(number, word)] of the page shown """
        start = self.page * WORDS_PER_PAGE
        return [(start + i + 1, w) for i, w in enumerate(self.mnemonic[start:start + WORDS_PER_PAGE])]

    def can_load(self) -> bool:
        return (self.mode in ("review", "confirm") and self.on_last_page and self.mnemonic_ok()
                and not self.bits.weak())

    def mnemonic_ok(self) -> bool:
        """ the words about to be handed over: N wordlist words with a valid checksum, equal to the bits typed """
        words = self.mnemonic
        if not isinstance(words, list) or len(words) != self.word_count:
            return False
        if any(type(w) is not str or w not in self.words_set for w in words) or words != self.bits.words():
            return False
        try:
            return bip39.mnemonic_is_valid(" ".join(words))
        except Exception:
            return False

    def enter_review(self) -> bool:
        words = self.bits.words()
        if words is None:
            return False
        self.mnemonic = words
        self.mode, self.page = "review", 0
        if self.fingerprint_for != tuple(words):
            self.fingerprint = None
        return True

    def after_render(self) -> bool:
        # the fingerprint costs a PBKDF2 (seconds on a Pi Zero): the words are drawn first
        if self.mode != "review" or self.fingerprint is not None or self.fingerprint_fn is None:
            return False
        if not self.mnemonic_ok():
            return False
        try:
            fingerprint = self.fingerprint_fn(list(self.mnemonic))
        except Exception:
            fingerprint = ""
        self.fingerprint = fingerprint if isinstance(fingerprint, str) else ""
        self.fingerprint_for = tuple(self.mnemonic)
        return True

    # ----------------------------------------------------------------------------- drawing
    def dashed_box(self, rect, color, dash=5, gap=4):
        d = self.image_draw
        x1, y1, x2, y2 = rect
        x = x1
        while x < x2:
            end = min(x + dash, x2)
            d.line((x, y1, end, y1), fill=color)
            d.line((x, y2, end, y2), fill=color)
            x += dash + gap
        y = y1
        while y < y2:
            end = min(y + dash, y2)
            d.line((x1, y, x1, end), fill=color)
            d.line((x2, y, x2, end), fill=color)
            y += dash + gap

    def draw_bits(self):
        d = self.image_draw
        b = self.bits
        gap = 3 if self.word_count <= 12 else 2
        seg = (W - 2 * PAD - gap * (self.word_count - 1)) / self.word_count
        for i in range(self.word_count):
            x = PAD + i * (seg + gap)
            color = (GUIConstants.ACCENT_COLOR if i == b.index
                     else "#2C6E8C" if i < b.index else GUIConstants.INACTIVE_COLOR)
            d.rectangle((round(x), BAR_Y[0], round(x + seg) - 1, BAR_Y[1]), fill=color)

        shown = b.shown_bits()
        f_bit = self.font(28, mono=True)
        for i in range(BITS_PER_WORD):
            rect = bit_rect(i)
            center = ((rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2)
            if i >= b.needed:
                # checksum: computed, never typed. Dashed and without a panel; in the
                # accent colour (review of 0047: the label grey is 2.6:1 at 55 % brightness)
                self.dashed_box(rect, GUIConstants.ACCENT_COLOR)
                if i < len(shown):
                    d.text(center, shown[i], fill=GUIConstants.ACCENT_COLOR, font=f_bit, anchor="mm")
                continue
            if i < len(b.cur):
                d.rounded_rectangle(rect, radius=5, fill=PANEL, outline=GUIConstants.ACCENT_COLOR, width=1)
                d.text(center, b.cur[i], fill=GUIConstants.BODY_FONT_COLOR, font=f_bit, anchor="mm")
            elif i == len(b.cur):
                d.rounded_rectangle(rect, radius=5, fill=PANEL, outline=GUIConstants.BODY_FONT_COLOR, width=2)
            else:
                d.rounded_rectangle(rect, radius=5, fill=PANEL, outline=GUIConstants.INACTIVE_COLOR, width=1)

        if b.is_last:
            caption = _("{mine} bits from you + {checksum} checksum bits").format(mine=b.needed, checksum=BITS_PER_WORD - b.needed)
        else:
            caption = _("{typed} / {total} bits").format(typed=len(b.cur), total=BITS_PER_WORD)
        d.text((W / 2, CAPTION_Y), caption, fill=GUIConstants.LABEL_FONT_COLOR,
               font=self.font(15, bold=False), anchor="mm")

        index = b.current_index()
        if index is None:
            d.text((W / 2, RESULT_Y), "- - - -", fill=GUIConstants.INACTIVE_COLOR, font=self.font(28, mono=True), anchor="mm")
        else:
            number, word = f"{index:04d}", self.wordlist[index]
            f_num, f_word = self.font(28, mono=True), self.font(32, mono=True)
            w_num, w_word, space = d.textlength(number, font=f_num), d.textlength(word, font=f_word), 20
            x = (W - (w_num + space + w_word)) / 2
            d.text((x, RESULT_Y), number, fill=GUIConstants.ACCENT_COLOR, font=f_num, anchor="lm")
            d.text((x + w_num + space, RESULT_Y), word, fill=GUIConstants.BODY_FONT_COLOR, font=f_word, anchor="lm")

        can_type = len(b.cur) < b.needed
        self.button(KEY_DELETE, _("Delete"), "on" if b.can_delete() else "off", size=18)
        self.button(KEY_ZERO, "0", "on" if can_type else "off", size=44, mono=True)
        self.button(KEY_ONE, "1", "on" if can_type else "off", size=44, mono=True)
        self.button(KEY_NEXT, _("Review") if b.is_last else _("Next"), "primary" if self.can_go_on() else "off", size=18)

    def can_go_on(self) -> bool:
        b = self.bits
        if not b.complete:
            return False
        return b.final_word() is not None if b.is_last else True

    def draw_review(self):
        d = self.image_draw
        _cols, _rows, _cw, _ch, size = grid(WORDS_PER_PAGE)
        f_num = self.font(size - 4, bold=False, mono=True)
        f_index = self.font(13, bold=False, mono=True)
        for slot, (number, word) in enumerate(self.page_words()):
            rect = cell_rect(slot, WORDS_PER_PAGE)
            d.rounded_rectangle(rect, radius=4, fill=PANEL, outline=GUIConstants.BUTTON_OUTLINE_COLOR)
            cy = (rect[1] + rect[3]) / 2
            d.text((rect[0] + 28, cy), f"{number}", fill=GUIConstants.LABEL_FONT_COLOR, font=f_num, anchor="rm")
            d.text((rect[0] + 34, cy), word, fill=GUIConstants.BODY_FONT_COLOR,
                   font=self.fit(word, size, rect[2] - rect[0] - 34 - 36, mono=True), anchor="lm")
            d.text((rect[2] - 5, cy), f"{self.wordlist.index(word):04d}", fill=GUIConstants.ACCENT_COLOR,
                   font=f_index, anchor="rm")

        if not self.on_last_page:
            status = _("Words 1-{last} of {total}").format(last=WORDS_PER_PAGE, total=self.word_count)
            color = GUIConstants.LABEL_FONT_COLOR
        elif self.bits.weak():
            status, color = _("Weak entropy: all bits equal"), GUIConstants.ERROR_COLOR
        elif not self.mnemonic_ok():
            status, color = _("Checksum error"), GUIConstants.ERROR_COLOR
        elif self.fingerprint:
            status = _("Checksum OK · fingerprint {fingerprint}").format(fingerprint=self.fingerprint)
            color = GUIConstants.SUCCESS_COLOR
        else:
            status, color = _("Checksum OK"), GUIConstants.SUCCESS_COLOR
        size = 18 if color == GUIConstants.ERROR_COLOR else 15
        d.text((W / 2, STATUS_Y), status, fill=color, font=self.fit(status, size, W - 2 * PAD, mono=True), anchor="mm")

        if not self.on_last_page:
            # no "Back" button here: where "Done" will be is "Delete" on the bits screen
            # (review of 0047). Back is the arrow at the top
            self.button(MAIN_BUTTON, _("Next: words {first}-{last}").format(first=WORDS_PER_PAGE + 1, last=self.word_count),
                        "primary", size=19)
        else:
            self.button(MAIN_BUTTON, _("Load into session"), "primary" if self.can_load() else "off", size=19)
            self.button(SIDE_BUTTON, _("Done"), size=19)

    def draw_confirm(self):
        d = self.image_draw
        question = _("Load this seed into the session?")
        d.text((W / 2, 96), question, fill=GUIConstants.BODY_FONT_COLOR,
               font=self.fit(question, 22, W - 2 * PAD), anchor="mm")
        line = _("{count} words").format(count=self.word_count) + (f" · {self.fingerprint}" if self.fingerprint else "")
        d.text((W / 2, 140), line, fill=GUIConstants.ACCENT_COLOR, font=self.font(20, mono=True), anchor="mm")
        for y, note in ((176, _("In memory until power-off.")), (202, _("Next: Finalize Seed (passphrase optional)."))):
            d.text((W / 2, y), note, fill=GUIConstants.LABEL_FONT_COLOR,
                   font=self.fit(note, 16, W - 2 * PAD, bold=False), anchor="mm")
        self.button(MAIN_BUTTON, _("Cancel"), size=19)
        self.button(CONFIRM_LOAD, _("Load"), "primary", size=19)

    def draw_leave(self):
        d = self.image_draw
        if self.leave_from == "review":
            question, detail = _("Leave? The words will not be loaded."), _("Not written down yet? They will be gone.")
        else:
            typed = len(self.bits.entropy_bits())
            question = _("Leave? The bits will be lost.")
            detail = _("1 bit typed so far") if typed == 1 else _("{typed} bits typed so far").format(typed=typed)
        d.text((W / 2, 84), question, fill=GUIConstants.BODY_FONT_COLOR,
               font=self.fit(question, 22, W - 2 * PAD), anchor="mm")
        d.text((W / 2, 118), detail, fill=GUIConstants.LABEL_FONT_COLOR,
               font=self.fit(detail, 16, W - 2 * PAD, bold=False), anchor="mm")
        self.button(LEAVE_STAY, _("Stay"), "primary", size=20)
        self.button(LEAVE_GO, _("Leave"), size=19)

    def _render(self):
        if self.mode == "bits" or (self.mode == "leave" and self.leave_from == "bits"):
            self.set_title(self.bits_title(self.bits.index))
        elif self.mode in ("review", "leave"):
            self.set_title(_("Your {count} words").format(count=self.word_count) if self.pages == 1
                           else _("{count} words · {page} of {pages}").format(count=self.word_count, page=self.page + 1, pages=self.pages))
        else:
            self.set_title(_("Load seed"))
        super()._render()
        if self.mode == "bits":
            self.draw_bits()
        elif self.mode == "leave":
            self.draw_leave()
        elif self.mode == "review":
            self.draw_review()
        else:
            self.draw_confirm()

    # ------------------------------------------------------------------------------- input
    def action_at(self, x, y):
        """ What a tap at (x, y) means on the screen as it is now, or None """
        if self.is_back_touch(x, y):
            return ("back",)
        if self.mode == "leave":
            if inside(LEAVE_STAY, x, y, 3):
                return ("stay",)
            if inside(LEAVE_GO, x, y, 3):
                return ("leave",)
            return None
        if self.mode == "bits":
            b = self.bits
            if inside(KEY_ZERO, x, y, 3):
                return ("bit", "0") if len(b.cur) < b.needed else None
            if inside(KEY_ONE, x, y, 3):
                return ("bit", "1") if len(b.cur) < b.needed else None
            if inside(KEY_DELETE, x, y, 3):
                return ("delete",) if b.can_delete() else None
            if inside(KEY_NEXT, x, y, 3):
                return ("next",) if self.can_go_on() else None
            return None
        if self.mode == "review":
            if inside(MAIN_BUTTON, x, y, 3):
                if not self.on_last_page:
                    return ("page",)
                return ("load",) if self.can_load() else None
            if inside(SIDE_BUTTON, x, y, 3):
                return ("done",) if self.on_last_page else None
            return None
        if inside(MAIN_BUTTON, x, y, 3):
            return ("cancel",)
        if inside(CONFIRM_LOAD, x, y, 3):
            return ("confirm",) if self.can_load() else None
        return None

    def go(self, mode: str, page: int = None):
        """ another set of buttons: the input guard starts again (see the module docstring) """
        self.mode = mode
        if page is not None:
            self.page = page
        self.rearm_guard = True

    def apply(self, action):
        """ One user action. Returns what `display()` must return, or _STAY """
        if not isinstance(action, tuple) or not action:
            return _STAY
        kind = action[0]
        allowed = {"bits": ("back", "bit", "delete", "next"),
                   "leave": ("back", "stay", "leave"),
                   "review": ("back", "page", "load", "done"),
                   "confirm": ("back", "cancel", "confirm")}[self.mode]
        if kind not in allowed:
            return _STAY
        if self.mode == "bits":
            if kind == "back":
                if not self.bits.can_delete():
                    return RET_CODE__BACK_BUTTON        # nothing typed, nothing to lose
                self.leave_from = "bits"
                self.go("leave")
            elif kind == "bit":
                if len(action) == 2:
                    self.bits.add(action[1])
            elif kind == "delete":
                self.bits.delete()
            elif kind == "next":
                if self.bits.is_last:
                    if self.enter_review():
                        self.rearm_guard = True
                else:
                    self.bits.advance()
            return _STAY
        if self.mode == "leave":
            from_review = self.leave_from == "review"
            if kind == "leave":
                return DONE if from_review else RET_CODE__BACK_BUTTON
            self.go("review" if from_review else "bits")    # Stay, or Back again: nothing is lost
            return _STAY
        if self.mode == "review":
            if kind == "back":
                if self.page > 0:
                    self.go("review", self.page - 1)
                else:
                    self.go("bits")                     # the last word, with the user's bits as typed
            elif kind == "page":
                if not self.on_last_page:
                    self.go("review", self.page + 1)
            elif kind == "load":
                if self.can_load():
                    self.go("confirm")
            elif kind == "done":
                if self.on_last_page:
                    # asks first: "Done" is next to "Load into session", and the words
                    # may not be on paper yet (second review of 0047)
                    self.leave_from = "review"
                    self.go("leave")
            return _STAY
        if kind == "confirm":
            if self.can_load():
                return list(self.mnemonic)
            return _STAY
        self.go("review")                               # Cancel or Back: the words again
        return _STAY


@dataclass
class SeedMaxWordListScreen(_SeedMaxTapScreen):
    title: str = "BIP-39 word list"
    wordlist: list = None

    def __post_init__(self):
        super().__post_init__()
        self.mode = "az"
        self.text = ""          # A-Z: the prefix typed
        self.number = ""        # 0-2047: the digits typed
        self.offset = 0

    # ------------------------------------------------------------------------------- state
    def found(self) -> list:
        """ the wordlist indexes listed, in order """
        if self.mode == "az":
            return [i for i, w in enumerate(self.wordlist) if w.startswith(self.text)]
        start = int(self.number) if self.number else 0
        return list(range(start, len(self.wordlist))) if start < len(self.wordlist) else []

    def live_letters(self) -> set:
        return {w[len(self.text)] for w in self.wordlist if w.startswith(self.text) and len(w) > len(self.text)}

    def rows(self) -> list:
        """ [(index, word, bits in groups of 4-4-3)] of the rows shown """
        out = []
        for i in self.found()[self.offset:self.offset + ROWS_SHOWN]:
            b = bits_of(i)
            out.append((i, self.wordlist[i], f"{b[:4]} {b[4:8]} {b[8:]}"))
        return out

    def keys(self) -> dict:
        """ key -> drawn rect, for the mode shown """
        out = {}
        if self.mode == "az":
            for r, row in enumerate(AZ_ROWS):
                last = r == len(AZ_ROWS) - 1
                width = len(row) * AZ_KEY_W + (len(row) - 1) * AZ_GAP + ((AZ_GAP + AZ_DELETE_W) if last else 0)
                x = round((W - width) / 2)
                y = AZ_TOP + r * (AZ_KEY_H + AZ_GAP)
                for ch in row:
                    out[ch] = (x, y, x + AZ_KEY_W, y + AZ_KEY_H)
                    x += AZ_KEY_W + AZ_GAP
                if last:
                    out[DELETE] = (x, y, x + AZ_DELETE_W, y + AZ_KEY_H)
            return out
        for r, row in enumerate(NUM_ROWS):
            last = r == len(NUM_ROWS) - 1
            count = len(row) + (1 if last else 0)
            width = count * NUM_KEY_W + (count - 1) * NUM_GAP
            x = round((W - width) / 2)
            y = NUM_TOP + r * (NUM_KEY_H + NUM_GAP)
            for ch in row:
                out[ch] = (x, y, x + NUM_KEY_W, y + NUM_KEY_H)
                x += NUM_KEY_W + NUM_GAP
            if last:
                out[DELETE] = (x, y, x + NUM_KEY_W, y + NUM_KEY_H)
        return out

    def key_live(self, key) -> bool:
        if key == DELETE:
            return bool(self.text if self.mode == "az" else self.number)
        if self.mode == "az":
            return key in self.live_letters()
        return len(self.number) < 4

    # ----------------------------------------------------------------------------- drawing
    def arrow(self, rect, up: bool, on: bool):
        d = self.image_draw
        d.rounded_rectangle(rect, radius=6, fill=GUIConstants.BUTTON_BACKGROUND_COLOR if on else OFF_FILL,
                            outline=GUIConstants.ACCENT_COLOR if on else GUIConstants.INACTIVE_COLOR, width=1)
        cx, cy = (rect[0] + rect[2]) / 2, (rect[1] + rect[3]) / 2
        tip, base = (cy - 7, cy + 6) if up else (cy + 7, cy - 6)
        d.polygon([(cx, tip), (cx - 10, base), (cx + 10, base)],
                  fill=GUIConstants.ACCENT_COLOR if on else OFF_TEXT)

    def _render(self):
        super()._render()
        d = self.image_draw
        found = self.found()
        d.rounded_rectangle(FIELD, radius=4, fill=PANEL, outline=GUIConstants.ACCENT_COLOR, width=1)
        cy = (FIELD[1] + FIELD[3]) / 2
        typed = self.text if self.mode == "az" else self.number
        d.text((FIELD[0] + 10, cy), typed + "_", fill=GUIConstants.BODY_FONT_COLOR, font=self.font(22, mono=True), anchor="lm")
        if found:
            info = _("{first}-{last} of {total}").format(first=self.offset + 1, last=min(self.offset + ROWS_SHOWN, len(found)), total=len(found))
        else:
            info = _("max 2047")
        d.text((FIELD[2] - 10, cy), info, fill=GUIConstants.LABEL_FONT_COLOR, font=self.font(14, bold=False, mono=True), anchor="rm")
        self.button(MODE_AZ, "A-Z", "primary" if self.mode == "az" else "on", size=16)
        self.button(MODE_NUM, "0-2047", "primary" if self.mode == "num" else "on", size=16)

        f_index, f_word, f_bits = self.font(18, mono=True), self.font(20, mono=True), self.font(15, bold=False, mono=True)
        for slot, (index, word, bits) in enumerate(self.rows()):
            y = ROWS_TOP + slot * ROW_STEP
            d.rounded_rectangle((PAD, y, ROW_RIGHT, y + ROW_H), radius=4, fill=PANEL, outline=GUIConstants.BUTTON_OUTLINE_COLOR)
            cy = y + ROW_H / 2
            d.text((PAD + 10, cy), f"{index:04d}", fill=GUIConstants.ACCENT_COLOR, font=f_index, anchor="lm")
            d.text((PAD + 70, cy), word, fill=GUIConstants.BODY_FONT_COLOR, font=f_word, anchor="lm")
            d.text((ROW_RIGHT - 10, cy), bits, fill=GUIConstants.LABEL_FONT_COLOR, font=f_bits, anchor="rm")
        self.arrow(PAGE_UP, True, self.offset > 0)
        self.arrow(PAGE_DOWN, False, self.offset + ROWS_SHOWN < len(found))

        for key, rect in self.keys().items():
            label = _("Del") if key == DELETE else key
            self.button(rect, label, "on" if self.key_live(key) else "off", size=18 if key == DELETE else 22,
                        mono=key != DELETE)

    # ------------------------------------------------------------------------------- input
    def action_at(self, x, y):
        if self.is_back_touch(x, y):
            return ("back",)
        if inside(MODE_AZ, x, y, 2):
            return ("mode", "az")
        if inside(MODE_NUM, x, y, 2):
            return ("mode", "num")
        if inside(PAGE_UP, x, y, 1):
            return ("page", -1) if self.offset > 0 else None
        if inside(PAGE_DOWN, x, y, 1):
            return ("page", 1) if self.offset + ROWS_SHOWN < len(self.found()) else None
        gap = AZ_GAP if self.mode == "az" else NUM_GAP
        for key, rect in self.keys().items():
            if inside(rect, x, y, gap // 2):
                return ("key", key) if self.key_live(key) else None
        return None

    def apply(self, action):
        if not isinstance(action, tuple) or not action or (action[0] in ("mode", "page", "key") and len(action) != 2):
            return _STAY
        kind = action[0]
        if kind == "back":
            return RET_CODE__BACK_BUTTON
        if kind == "mode":
            if action[1] in ("az", "num") and action[1] != self.mode:
                self.mode, self.offset = action[1], 0
        elif kind == "page":
            if action[1] not in (1, -1):
                return _STAY
            offset = self.offset + ROWS_SHOWN * action[1]
            if 0 <= offset < len(self.found()):
                self.offset = offset
        elif kind == "key":
            key = action[1]
            if key not in self.keys() or not self.key_live(key):
                return _STAY
            if key == DELETE:
                if self.mode == "az":
                    self.text = self.text[:-1]
                else:
                    self.number = self.number[:-1]
            elif self.mode == "az":
                self.text += key
            else:
                self.number += key
            self.offset = 0
        return _STAY


@dataclass
class SeedMaxGuideScreen(_SeedMaxTapScreen):
    title: str = "Instructions"
    pages: list = None          # [dict], see the module docstring
    page: int = 0

    def __post_init__(self):
        self.title = self.page_title()
        super().__post_init__()

    def page_title(self) -> str:
        return _("Instructions") + f" {self.page + 1}/{len(self.pages)}"

    def wrap(self, text: str, width: int = None) -> list:
        f = self.font(GUIDE_FONT, bold=False)
        if width is None:
            width = W - PAD - GUIDE_TEXT_X
        lines, line = [], ""
        for word in text.split():
            trial = f"{line} {word}".strip()
            if line and self.image_draw.textlength(trial, font=f) > width:
                lines.append(line)
                line = word
            else:
                line = trial
        if line:
            lines.append(line)
        return lines

    def layout(self, page: int) -> list:
        """ [(kind, y, content)] of `page`, top to bottom: demo, lead, rules, point, foot """
        data, out, y = self.pages[page], [], GUIDE_TOP
        if data.get("demo"):
            out.append(("demo", y, data["demo"]))
            y += GUIDE_DEMO_H + GUIDE_PARA + 3
        if data.get("lead"):
            lines = self.wrap(_(data["lead"]), W - 2 * PAD)
            out.append(("lead", y, lines))
            y += len(lines) * GUIDE_LINE + GUIDE_PARA
        if data.get("rules"):
            out.append(("rules", y, data["rules"]))
            y += len(data["rules"]) * GUIDE_RULE_H + 6 + GUIDE_PARA + 1
        for text in data.get("points", ()):
            lines = self.wrap(_(text))
            out.append(("point", y, lines))
            y += len(lines) * GUIDE_LINE + GUIDE_PARA
        if data.get("foot"):
            out.append(("foot", y + 1, [_(data["foot"])]))
            y += GUIDE_LINE
        self._bottom = y
        return out

    def page_bottom(self, page: int) -> int:
        self.layout(page)
        return self._bottom

    def _render(self):
        self.set_title(self.page_title())
        super()._render()
        d = self.image_draw
        data = self.pages[self.page]
        heading, right = _(data["title"]), W - PAD
        if data.get("badge"):
            label, kind = _(data["badge"][0]).upper(), data["badge"][1]
            color = {"best": GUIConstants.SUCCESS_COLOR, "bad": GUIConstants.DIRE_WARNING_COLOR}.get(kind, GUIConstants.INFO_COLOR)
            bf = self.font(11)
            bw = int(d.textlength(label, font=bf)) + 16
            d.rounded_rectangle((W - PAD - bw, GUIDE_HEAD_Y - 10, W - PAD, GUIDE_HEAD_Y + 10), radius=10, outline=color, width=1)
            d.text((W - PAD - bw / 2, GUIDE_HEAD_Y), label, fill=color, font=bf, anchor="mm")
            right = W - PAD - bw - 8
        d.text((PAD, GUIDE_HEAD_Y), heading, fill=GUIConstants.ACCENT_COLOR,
               font=self.fit(heading, 19, right - PAD), anchor="lm")
        f = self.font(GUIDE_FONT, bold=False)
        for kind, y, content in self.layout(self.page):
            if kind == "lead":
                for n, line in enumerate(content):
                    d.text((PAD, y + n * GUIDE_LINE), line, fill=GUIConstants.BODY_FONT_COLOR, font=f, anchor="la")
            elif kind == "rules":
                bottom = y + len(content) * GUIDE_RULE_H + 6
                d.rounded_rectangle((PAD, y, W - PAD, bottom), radius=6, fill=PANEL, outline=GUIConstants.BUTTON_OUTLINE_COLOR)
                for n, (label, value) in enumerate(content):
                    cy = y + 3 + n * GUIDE_RULE_H + GUIDE_RULE_H // 2
                    d.text((PAD + 12, cy), _(label), fill=GUIConstants.BODY_FONT_COLOR, font=self.font(15), anchor="lm")
                    if value in ("0", "1"):
                        d.text((W - PAD - 14, cy), value, fill=GUIConstants.ACCENT_COLOR, font=self.font(19, mono=True), anchor="rm")
                        d.text((W - PAD - 34, cy), "bit", fill=GUIDE_MUTED, font=self.font(12, bold=False), anchor="rm")
                    else:
                        d.text((W - PAD - 14, cy), _(value), fill=GUIDE_MUTED, font=self.font(14, bold=False), anchor="rm")
            elif kind == "demo":
                bits, index, word = content
                x = PAD
                for n, bit in enumerate(bits):
                    if n in (4, 8):
                        x += 6
                    d.rounded_rectangle((x, y, x + 20, y + GUIDE_DEMO_H), radius=3, fill=PANEL, outline=GUIConstants.BUTTON_OUTLINE_COLOR)
                    d.text((x + 10, y + GUIDE_DEMO_H // 2), bit, fill=GUIConstants.BODY_FONT_COLOR, font=self.font(15, mono=True), anchor="mm")
                    x += 23
                cy = y + GUIDE_DEMO_H // 2
                d.line((x + 8, cy, x + 26, cy), fill=GUIDE_MUTED, width=2)
                d.polygon(((x + 26, cy - 5), (x + 33, cy), (x + 26, cy + 5)), fill=GUIDE_MUTED)
                d.text((x + 44, cy), index, fill=GUIDE_MUTED, font=self.font(15, bold=False, mono=True), anchor="lm")
                d.text((x + 84, cy), word, fill=GUIConstants.ACCENT_COLOR, font=self.font(17), anchor="lm")
            elif kind == "point":
                d.ellipse((PAD + 4, y + 7, PAD + 9, y + 12), fill=GUIConstants.ACCENT_COLOR)
                for n, line in enumerate(content):
                    d.text((GUIDE_TEXT_X, y + n * GUIDE_LINE), line, fill=GUIConstants.BODY_FONT_COLOR, font=f, anchor="la")
            else:
                d.text((PAD, y), content[0], fill=GUIDE_MUTED, font=self.fit(content[0], 14, W - 2 * PAD, bold=False), anchor="la")
        self.button(GUIDE_PREV, _("Previous"), "on" if self.page > 0 else "off", size=18)
        self.button(GUIDE_NEXT, _("Done") if self.page == len(self.pages) - 1 else _("Next"), "primary", size=19)

    def action_at(self, x, y):
        if self.is_back_touch(x, y):
            return ("back",)
        if inside(GUIDE_PREV, x, y, 3):
            return ("previous",) if self.page > 0 else None
        if inside(GUIDE_NEXT, x, y, 3):
            return ("next",)
        return None

    def apply(self, action):
        if not isinstance(action, tuple) or not action:
            return _STAY
        kind = action[0]
        if kind == "back":
            return RET_CODE__BACK_BUTTON
        if kind == "previous":
            if self.page > 0:
                self.page -= 1
                self.rearm_guard = True
        elif kind == "next":
            if self.page >= len(self.pages) - 1:
                return DONE
            self.page += 1
            # review of 0049: "Done" of the last page is where "Next" is. A new page starts
            # the input guard again, so a double tap on Next can't close the last page unread
            self.rearm_guard = True
        return _STAY
