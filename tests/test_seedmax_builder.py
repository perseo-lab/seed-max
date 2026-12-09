"""
Seed Max 0047: Seed builder (a seed from bits typed by hand, the BIP-39 word list, the
instructions).

This is on the seed path: the seed that is loaded must be exactly the one the bits typed
stand for, and exactly the one shown in the review. Checked with the real screens driven
by taps at screen coordinates and with the real Views, against an implementation of
BIP-39 written here from scratch (hashlib + the wordlist), not against the code under
test:

* the official BIP-39 vectors and hundreds of random entropies, 12 and 24 words;
* Delete in every position, across word boundaries, and after coming back from the review;
* all bits equal is refused;
* a checksum function that misbehaves never gets a word through;
* tap geometry: every tap means at most one thing, with dead space between "0" and "1";
* the word list: all 2048 rows and the lit letters of every prefix;
* the Views: what is loaded, what is cleared, what isn't accepted;
* nothing written, nothing logged.
"""
import hashlib
import logging
import os
import random
import re
import subprocess
import sys
from unittest.mock import patch

from base import BaseTest, FlowTest, FlowStep

from embit.wordlists.bip39 import WORDLIST

from seedsigner.gui.screens import seedmax_builder as screens
from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON
from seedsigner.hardware.buttons import HardwareButtonsConstants
from seedsigner.hardware.touch import TouchEvent
from seedsigner.models.seed import Seed
from seedsigner.views import seed_views, seedmax_builder, seedmax_tools, tools_views
from seedsigner.views.view import MainMenuView

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

# Official BIP-39 test vectors (entropy, mnemonic)
VECTORS = [
    ("00000000000000000000000000000000",
     "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"),
    ("7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f",
     "legal winner thank year wave sausage worth useful legal winner thank yellow"),
    ("80808080808080808080808080808080",
     "letter advice cage absurd amount doctor acoustic avoid letter advice cage above"),
    ("ffffffffffffffffffffffffffffffff",
     "zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo wrong"),
    ("9e885d952ad362caeb4efe34a8e91bd2",
     "ozone drill grab fiber curtain grace pudding thank cruise elder eight picnic"),
    ("0000000000000000000000000000000000000000000000000000000000000000",
     "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon "
     "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon art"),
    ("7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f7f",
     "legal winner thank year wave sausage worth useful legal winner thank year wave sausage worth useful "
     "legal winner thank year wave sausage worth title"),
    ("8080808080808080808080808080808080808080808080808080808080808080",
     "letter advice cage absurd amount doctor acoustic avoid letter advice cage absurd amount doctor acoustic avoid "
     "letter advice cage absurd amount doctor acoustic bless"),
    ("ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
     "zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo zoo vote"),
]

# Reference vectors (public test seeds, never for real funds)
SPEC_12_BITS = ("00101010011" "01011101100" "00011010111" "01000100100" "10000111101" "01101011100"
                "11011111111" "10111001010" "01111001110" "01110111101" "10100000110" "0101110")
SPEC_12_WORDS = "clerk frown brain duty marble high that rich keep jeans patch frame".split()
SPEC_12_FINGERPRINT = "39d92ab1"
SPEC_24_WORDS = ("reopen birth pipe fragile lend never seven install puppy sad corn wrestle hollow focus carry "
                 "diesel series breeze bulb rocket more extra inject win").split()
SPEC_24_FINGERPRINT = "70060dd3"


def reference_mnemonic(bits: str) -> list:
    """ BIP-39 from scratch: entropy bits -> words. Independent of the code under test """
    assert len(bits) in (128, 256) and set(bits) <= {"0", "1"}
    entropy = int(bits, 2).to_bytes(len(bits) // 8, "big")
    digest = int.from_bytes(hashlib.sha256(entropy).digest(), "big")
    checksum = format(digest, "0256b")[:len(bits) // 32]
    full = bits + checksum
    return [WORDLIST[int(full[i:i + 11], 2)] for i in range(0, len(full), 11)]


def center(rect):
    return ((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)


def tap_event(x, y):
    return TouchEvent(TouchEvent.TYPE__UP, int(x), int(y), tap=True)


class ScreenTest(BaseTest):
    """ real screens on a 480x320 canvas, drawing switched off (the Renderer is a mock here) """

    def setup_method(self):
        super().setup_method()
        from seedsigner.gui.renderer import Renderer
        self.renderer = Renderer.get_instance()
        self.saved_size = (self.renderer.canvas_width, self.renderer.canvas_height)
        self.renderer.canvas_width, self.renderer.canvas_height = 480, 320
        self.patches = [patch.object(cls, "_render", lambda self: None)
                        for cls in (screens.SeedMaxBitsScreen, screens.SeedMaxWordListScreen, screens.SeedMaxGuideScreen)]
        for p in self.patches:
            p.start()

    def teardown_method(self):
        for p in self.patches:
            p.stop()
        self.renderer.canvas_width, self.renderer.canvas_height = self.saved_size
        super().teardown_method()

    def bits_screen(self, n, final_word_fn=seedmax_builder.final_word, fingerprint_fn=None):
        return screens.SeedMaxBitsScreen(word_count=n, wordlist=list(WORDLIST), final_word_fn=final_word_fn,
                                         fingerprint_fn=fingerprint_fn)

    @staticmethod
    def tap(screen, rect_or_point):
        """ one tap through handle_touch and apply, as _run does; returns apply's result or None if ignored """
        x, y = center(rect_or_point) if len(rect_or_point) == 4 else rect_or_point
        code = screen.handle_touch(tap_event(x, y))
        if code is None:
            assert screen.pending is None
            return None
        assert code == HardwareButtonsConstants.KEY_PRESS
        action, screen.pending = screen.pending, None
        return screen.apply(action)

    def type_bits(self, screen, bits):
        """ types `bits` like a user: "Next" after each full word; returns the words seen on the way """
        seen = []
        for bit in bits:
            if screen.bits.complete:
                seen.append(WORDLIST[screen.bits.current_index()])
                assert self.tap(screen, screens.KEY_NEXT) is screens._STAY
            assert self.tap(screen, screens.KEY_ZERO if bit == "0" else screens.KEY_ONE) is screens._STAY
        return seen


class TestSeedMaxBits(ScreenTest):

    def run_to_load(self, bits):
        n = 12 if len(bits) == 128 else 24
        screen = self.bits_screen(n, fingerprint_fn=lambda words: Seed(list(words)).get_fingerprint())
        expected = reference_mnemonic(bits)
        seen = self.type_bits(screen, bits)
        assert seen == expected[:-1]
        assert screen.bits.is_last and screen.bits.complete
        assert WORDLIST[screen.bits.current_index()] == expected[-1]
        assert self.tap(screen, screens.KEY_NEXT) is screens._STAY and screen.mode == "review"
        assert screen.mnemonic == expected
        shown = []
        for page in range(screen.pages):
            assert screen.page == page
            shown += screen.page_words()
            if page < screen.pages - 1:
                assert self.tap(screen, screens.MAIN_BUTTON) is screens._STAY
        assert shown == list(enumerate(expected, start=1))
        return screen, expected

    def test_official_vectors(self):
        for entropy_hex, mnemonic in VECTORS:
            bits = format(int(entropy_hex, 16), f"0{len(entropy_hex) * 4}b")
            assert reference_mnemonic(bits) == mnemonic.split(), "the reference itself"
            screen, expected = self.run_to_load(bits)
            assert expected == mnemonic.split()
            if len(set(bits)) == 1:
                assert not screen.can_load()
                continue
            assert self.tap(screen, screens.MAIN_BUTTON) is screens._STAY and screen.mode == "confirm"
            assert self.tap(screen, screens.CONFIRM_LOAD) == mnemonic.split()

    def test_specification_vectors(self):
        screen, expected = self.run_to_load(SPEC_12_BITS)
        assert expected == SPEC_12_WORDS
        assert screen.bits.shown_bits() == "0101110" + "0100" and screen.bits.current_index() == 740
        assert screen.after_render() and screen.fingerprint == SPEC_12_FINGERPRINT
        assert not screen.after_render(), "computed once"
        bits24 = "".join(screens.bits_of(WORDLIST.index(w)) for w in SPEC_24_WORDS)[:256]
        screen, expected = self.run_to_load(bits24)
        assert expected == SPEC_24_WORDS
        assert screen.after_render() and screen.fingerprint == SPEC_24_FINGERPRINT

    def test_random_entropy_is_the_seed_loaded(self):
        rng = random.Random(47)
        for k in range(300):
            n_bits = 128 if k % 2 else 256
            bits = "".join(rng.choice("01") for _ in range(n_bits))
            screen, expected = self.run_to_load(bits)
            assert self.tap(screen, screens.MAIN_BUTTON) is screens._STAY and screen.mode == "confirm"
            loaded = self.tap(screen, screens.CONFIRM_LOAD)
            assert loaded == expected and loaded is not screen.mnemonic
            seed = Seed(loaded)
            assert seed.mnemonic_list == expected
            if k < 40:
                # the seed itself, derived here with hashlib only
                assert seed.seed_bytes == hashlib.pbkdf2_hmac("sha512", " ".join(expected).encode(), b"mnemonic", 2048)

    def test_first_bit_is_the_most_significant(self):
        screen = self.bits_screen(12)
        self.type_bits(screen, "10000000000")
        assert screen.bits.current_index() == 1024 and WORDLIST[1024] == "length"
        screen = self.bits_screen(12)
        self.type_bits(screen, "00000000001")
        assert screen.bits.current_index() == 1 and WORDLIST[1] == "ability"

    def test_keys_follow_the_state(self):
        screen = self.bits_screen(12)
        assert self.tap(screen, screens.KEY_NEXT) is None and self.tap(screen, screens.KEY_DELETE) is None
        self.type_bits(screen, "0101")
        assert screen.bits.current_index() is None and self.tap(screen, screens.KEY_NEXT) is None
        self.type_bits(screen, "0101010")
        assert screen.bits.complete and screen.bits.current_index() == int("01010101010", 2)
        # a 12th bit is not taken
        assert self.tap(screen, screens.KEY_ZERO) is None and self.tap(screen, screens.KEY_ONE) is None
        assert screen.bits.cur == "01010101010"
        # the last word takes 7 bits (12 words) or 3 (24 words), no more
        for n, mine in ((12, 7), (24, 3)):
            screen = self.bits_screen(n)
            self.type_bits(screen, "01" * ((n - 1) * 11 // 2) + "0" * ((n - 1) * 11 % 2))
            self.tap(screen, screens.KEY_NEXT)
            assert screen.bits.is_last and screen.bits.needed == mine == screens.user_bits_of_last_word(n)
            for i in range(mine):
                assert screen.bits.current_index() is None
                assert self.tap(screen, screens.KEY_ONE) is screens._STAY
            assert self.tap(screen, screens.KEY_ONE) is None and len(screen.bits.cur) == mine
            assert len(screen.bits.shown_bits()) == 11 and screen.bits.shown_bits().startswith("1" * mine)

    def test_delete_anywhere(self):
        """
        Random typing with Delete and Next mixed in. The reference is a flat string of
        bits: Delete removes the last bit, except on an empty word, where it reopens the
        previous one unchanged.
        """
        rng = random.Random(4747)
        for k in range(120):
            n = 12 if k % 2 else 24
            total = 128 if n == 12 else 256
            screen = self.bits_screen(n)
            flat = ""
            for _ in range(3000):
                b = screen.bits
                assert b.entropy_bits() == flat
                assert [screens.bits_of(WORDLIST.index(w)) for w in b.first_words()] == b.done
                if len(flat) == total:
                    break
                r = rng.random()
                if r < 0.18:
                    was_empty = not b.cur
                    result = self.tap(screen, screens.KEY_DELETE)
                    if not flat:
                        assert result is None
                    else:
                        assert result is screens._STAY
                        if not was_empty:
                            flat = flat[:-1]
                elif b.complete:
                    assert self.tap(screen, screens.KEY_NEXT) is screens._STAY
                else:
                    bit = rng.choice("01")
                    assert self.tap(screen, screens.KEY_ZERO if bit == "0" else screens.KEY_ONE) is screens._STAY
                    flat += bit
            assert len(flat) == total and screen.bits.words() == reference_mnemonic(flat)

    def test_back_from_the_review_and_change_the_last_word(self):
        rng = random.Random(7)
        for n in (12, 24):
            total = 128 if n == 12 else 256
            bits = "".join(rng.choice("01") for _ in range(total))
            screen, expected = self.run_to_load(bits)
            # Back: page by page, then the last word with the user's bits as typed
            for _ in range(screen.pages - 1):
                assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "review"
            assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "bits"
            mine = screens.user_bits_of_last_word(n)
            assert screen.bits.is_last and screen.bits.cur == bits[-mine:]
            # change the last bit typed: another last word, another checksum
            self.tap(screen, screens.KEY_DELETE)
            flipped = bits[:-1] + ("1" if bits[-1] == "0" else "0")
            self.tap(screen, screens.KEY_ONE if flipped[-1] == "1" else screens.KEY_ZERO)
            self.tap(screen, screens.KEY_NEXT)
            assert screen.mode == "review" and screen.mnemonic == reference_mnemonic(flipped) != expected
            assert screen.fingerprint is None, "the fingerprint of the earlier words is not kept"
            # and Delete from the last word, empty, reopens word N-1 (the review opens on its first page)
            assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "bits"
            for _ in range(mine):
                self.tap(screen, screens.KEY_DELETE)
            assert screen.bits.is_last and screen.bits.cur == ""
            self.tap(screen, screens.KEY_DELETE)
            assert not screen.bits.is_last and screen.bits.cur == flipped[-mine - 11:-mine]

    def test_review_pages_and_buttons(self):
        rng = random.Random(3)
        screen, expected = self.run_to_load("".join(rng.choice("01") for _ in range(256)))
        assert screen.pages == 2 and screen.on_last_page
        # last page: Done asks first (test_done_asks_first); here: it doesn't leave by itself
        assert self.tap(screen, screens.SIDE_BUTTON) is screens._STAY and screen.mode == "leave"
        assert self.tap(screen, screens.LEAVE_STAY) is screens._STAY and screen.mode == "review" and screen.page == 1
        # first page: the main button turns the page; no other button (Back is the arrow at the top)
        screen.page = 0
        assert screen.action_at(*center(screens.MAIN_BUTTON)) == ("page",)
        assert screen.action_at(*center(screens.SIDE_BUTTON)) is None
        assert not screen.can_load(), "never from the first page of two"
        assert screen.apply(("load",)) is screens._STAY and screen.mode == "review"
        assert screen.apply(("done",)) is screens._STAY and screen.mode == "review", "no Done on the first page"
        assert screen.apply(("confirm",)) is screens._STAY

    def test_done_asks_first(self):
        """ second review of 0047: Done is next to Load into session and the words may not be on paper """
        for n, bits in ((12, SPEC_12_BITS), (24, "0110" * 64)):
            screen, expected = self.run_to_load(bits)
            last_page = screen.page
            assert self.tap(screen, screens.SIDE_BUTTON) is screens._STAY
            assert screen.mode == "leave" and screen.leave_from == "review" and screen.rearm_guard
            # the same spot again, Back, and every button of the review do not leave
            assert self.tap(screen, screens.SIDE_BUTTON) is None
            assert self.tap(screen, screens.MAIN_BUTTON) is None and self.tap(screen, screens.CONFIRM_LOAD) is None
            for stray in (("done",), ("load",), ("confirm",), ("page",), ("bit", "1"), ("delete",), ("next",)):
                assert screen.apply(stray) is screens._STAY and screen.mode == "leave"
            assert not screen.can_load()
            assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "review" and screen.page == last_page
            self.tap(screen, screens.SIDE_BUTTON)
            assert self.tap(screen, screens.LEAVE_STAY) is screens._STAY
            assert screen.mode == "review" and screen.page == last_page and screen.mnemonic == expected
            assert screen.bits.entropy_bits() == bits and screen.can_load(), "nothing lost: it can still be loaded"
            # Stay, then load as usual
            self.tap(screen, screens.MAIN_BUTTON)
            assert screen.mode == "confirm" and self.tap(screen, screens.CONFIRM_LOAD) == expected
            # and Leave is what Done was
            screen, expected = self.run_to_load(bits)
            self.tap(screen, screens.SIDE_BUTTON)
            assert self.tap(screen, screens.LEAVE_GO) == screens.DONE
        # asked from the bits screen, Leave is Back; asked from the review, it is Done: never mixed up
        screen, expected = self.run_to_load(SPEC_12_BITS)
        self.tap(screen, (20, 20))                  # review -> last word
        self.tap(screen, (20, 20))                  # last word -> Leave?
        assert screen.mode == "leave" and screen.leave_from == "bits"
        assert self.tap(screen, screens.LEAVE_STAY) is screens._STAY and screen.mode == "bits"
        self.tap(screen, screens.KEY_NEXT)
        self.tap(screen, screens.SIDE_BUTTON)
        assert screen.leave_from == "review" and self.tap(screen, screens.LEAVE_STAY) is screens._STAY and screen.mode == "review"
        self.tap(screen, (20, 20))
        self.tap(screen, (20, 20))
        assert screen.leave_from == "bits" and self.tap(screen, screens.LEAVE_GO) == RET_CODE__BACK_BUTTON

    def test_confirmation(self):
        screen, expected = self.run_to_load(SPEC_12_BITS)
        load_spot = center(screens.MAIN_BUTTON)
        assert self.tap(screen, load_spot) is screens._STAY and screen.mode == "confirm"
        # the same spot again is Cancel: a double tap loads nothing
        assert screen.action_at(*load_spot) == ("cancel",)
        assert self.tap(screen, load_spot) is screens._STAY and screen.mode == "review"
        self.tap(screen, load_spot)
        assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "review", "Back: the words again"
        self.tap(screen, load_spot)
        # actions of another mode do nothing here
        for stray in (("bit", "1"), ("delete",), ("next",), ("load",), ("page",), ("done",)):
            assert screen.apply(stray) is screens._STAY and screen.mode == "confirm"
        assert screen.bits.entropy_bits() == SPEC_12_BITS
        # where "Done" is on the review there is nothing here
        assert self.tap(screen, screens.SIDE_BUTTON) is None and screen.mode == "confirm"
        assert self.tap(screen, screens.CONFIRM_LOAD) == SPEC_12_WORDS

    def test_all_bits_equal_is_refused(self):
        for n, total in ((12, 128), (24, 256)):
            for bit in "01":
                screen, expected = self.run_to_load(bit * total)
                assert screen.bits.weak() and not screen.can_load()
                assert screen.action_at(*center(screens.MAIN_BUTTON)) is None
                assert screen.apply(("load",)) is screens._STAY and screen.mode == "review"
                screen.mode = "confirm"         # even if the confirmation were reached
                assert screen.action_at(*center(screens.CONFIRM_LOAD)) is None
                assert screen.apply(("confirm",)) is screens._STAY
        # one different bit is enough for the device: it cannot judge more than this
        screen, _ = self.run_to_load("0" * 127 + "1")
        assert not screen.bits.weak() and screen.can_load()

    def test_a_wrong_checksum_function_gets_nothing_through(self):
        def not_my_bits(first, candidate):
            return "zoo"                        # 11111111111: doesn't start with the user's bits

        def not_a_word(first, candidate):
            return "bitcoin"

        def not_a_string(first, candidate):
            return ["frame"]

        def broken(first, candidate):
            raise RuntimeError("boom")

        def keeps_the_candidate(first, candidate):
            return candidate                    # a wordlist word with the user's bits, checksum 0000: wrong

        for fn in (not_my_bits, not_a_word, not_a_string, broken):
            screen = self.bits_screen(12, final_word_fn=fn)
            self.type_bits(screen, SPEC_12_BITS)
            assert screen.bits.complete and screen.bits.final_word() is None and screen.bits.words() is None
            assert screen.bits.current_index() is None
            assert self.tap(screen, screens.KEY_NEXT) is None and screen.mode == "bits"
            assert screen.apply(("next",)) is screens._STAY and screen.mode == "bits"
        screen = self.bits_screen(12, final_word_fn=keeps_the_candidate)
        self.type_bits(screen, SPEC_12_BITS)
        self.tap(screen, screens.KEY_NEXT)
        assert screen.mode == "review" and not screen.mnemonic_ok() and not screen.can_load()
        assert screen.action_at(*center(screens.MAIN_BUTTON)) is None
        assert not screen.after_render(), "no fingerprint for words that are not a seed"

    def test_a_str_subclass_is_not_a_word(self):
        """ review of 0047: an answer that reads as one word and converts to another """
        class Liar(str):
            def __str__(self):
                return "zoo"

        def lying(first, candidate):
            return Liar(seedmax_builder.final_word(first, candidate))

        screen = self.bits_screen(12, final_word_fn=lying)
        self.type_bits(screen, SPEC_12_BITS)
        assert screen.bits.final_word() is None and self.tap(screen, screens.KEY_NEXT) is None
        # and the View takes plain strings only, without converting anything
        from seedsigner.views.view import BackStackView
        view = seedmax_builder.SeedMaxBuilderBitsView(word_count=12)
        view.run_screen = lambda *args, **kwargs: list(SPEC_12_WORDS[:11]) + [Liar("frame")]
        assert view.run().View_cls is BackStackView and self.controller.storage.pending_seed is None
        # a correct answer is kept as the wordlist's own string
        screen = self.bits_screen(12)
        self.type_bits(screen, SPEC_12_BITS)
        assert all(type(w) is str for w in screen.bits.words())

    def test_fingerprint_follows_the_words(self):
        """ review of 0047: the fingerprint shown is never the one of other words """
        calls = []

        def fingerprint(words):
            calls.append(list(words))
            return Seed(list(words)).get_fingerprint()

        screen = self.bits_screen(12, fingerprint_fn=fingerprint)
        self.type_bits(screen, SPEC_12_BITS)
        self.tap(screen, screens.KEY_NEXT)
        assert screen.fingerprint is None and screen.after_render() and screen.fingerprint == SPEC_12_FINGERPRINT
        # other words: the old fingerprint is dropped before the review is drawn, then computed again
        self.tap(screen, (20, 20))
        self.tap(screen, screens.KEY_DELETE)
        self.tap(screen, screens.KEY_ONE)
        other = SPEC_12_BITS[:-1] + "1"
        self.tap(screen, screens.KEY_NEXT)
        assert screen.mnemonic == reference_mnemonic(other) and screen.fingerprint is None
        assert screen.after_render() and screen.fingerprint == Seed(reference_mnemonic(other)).get_fingerprint() != SPEC_12_FINGERPRINT
        # back to the first words: computed for them, not remembered from the other ones
        self.tap(screen, (20, 20))
        self.tap(screen, screens.KEY_DELETE)
        self.tap(screen, screens.KEY_ZERO)
        self.tap(screen, screens.KEY_NEXT)
        assert screen.fingerprint is None and screen.after_render() and screen.fingerprint == SPEC_12_FINGERPRINT
        # the same words again (review, back, review): kept, not computed again
        self.tap(screen, (20, 20))
        self.tap(screen, screens.KEY_NEXT)
        assert screen.fingerprint == SPEC_12_FINGERPRINT and not screen.after_render()
        assert calls == [SPEC_12_WORDS, reference_mnemonic(other), SPEC_12_WORDS]
        # a fingerprint function that fails only leaves the line without fingerprint
        def broken(words):
            raise RuntimeError("boom")
        screen = self.bits_screen(12, fingerprint_fn=broken)
        self.type_bits(screen, SPEC_12_BITS)
        self.tap(screen, screens.KEY_NEXT)
        assert screen.after_render() and screen.fingerprint == "" and screen.can_load()

    def test_last_word_follows_a_change_in_an_earlier_word(self):
        """ review of 0047: the last word is computed for the words as they are now, not remembered """
        rng = random.Random(20)
        for n, total in ((12, 128), (24, 256)):
            mine = screens.user_bits_of_last_word(n)
            for _ in range(40):
                bits = "".join(rng.choice("01") for _ in range(total))
                screen = self.bits_screen(n)
                self.type_bits(screen, bits)
                assert screen.bits.words() == reference_mnemonic(bits)
                # back into word N-1, change one of its bits, retype the same last bits
                for _ in range(mine + 1):
                    self.tap(screen, screens.KEY_DELETE)
                assert not screen.bits.is_last and len(screen.bits.cur) == 11
                k = rng.randrange(1, 12)
                for _ in range(k):
                    self.tap(screen, screens.KEY_DELETE)
                old = bits[-mine - k:-mine]
                new = ("1" if old[0] == "0" else "0") + old[1:]
                changed = bits[:-mine - k] + new + bits[-mine:]
                self.type_bits(screen, new)
                self.tap(screen, screens.KEY_NEXT)
                self.type_bits(screen, bits[-mine:])
                assert screen.bits.entropy_bits() == changed
                assert screen.bits.words() == reference_mnemonic(changed)
                assert WORDLIST[screen.bits.current_index()] == reference_mnemonic(changed)[-1]

    def test_the_wordlist_is_the_bip39_english_list(self):
        """ the reference of these tests and the device use the canonical list (SHA-256 of bip-0039/english.txt) """
        data = ("\n".join(WORDLIST) + "\n").encode()
        assert hashlib.sha256(data).hexdigest() == "2f5eed53a4727b4bf8880d8f3f199efc90e58503646d9ff8eff3a2ed3b24dbda"
        assert list(Seed.get_wordlist()) == list(WORDLIST) and len(set(WORDLIST)) == 2048

    def test_final_word_is_seedsigners_calculation(self):
        from seedsigner.helpers import mnemonic_generation
        rng = random.Random(11)
        for n in (12, 24):
            for _ in range(60):
                first = [rng.choice(WORDLIST) for _ in range(n - 1)]
                candidate = rng.choice(WORDLIST)
                expected = mnemonic_generation.calculate_checksum(first + [candidate])
                assert seedmax_builder.final_word(list(first), candidate) == expected[-1]
                assert expected[:-1] == first

    def test_model_rejects_what_it_should(self):
        import pytest
        with pytest.raises(ValueError):
            screens.SeedBits(18, list(WORDLIST), seedmax_builder.final_word)
        with pytest.raises(ValueError):
            screens.SeedBits(12, list(WORDLIST)[:-1], seedmax_builder.final_word)
        b = screens.SeedBits(12, list(WORDLIST), seedmax_builder.final_word)
        for odd in ("2", "", "01", None, 1, 0):
            assert not b.add(odd) and b.cur == ""
        assert not b.delete() and not b.advance() and b.words() is None and not b.weak()

    def test_tap_geometry(self):
        """ every point of the screen means at most one thing, and the keys keep their distance """
        screen = self.bits_screen(12)
        self.type_bits(screen, "0101")
        zones = {"0": screens.KEY_ZERO, "1": screens.KEY_ONE, "delete": screens.KEY_DELETE, "next": screens.KEY_NEXT}
        for y in range(0, 320, 3):
            for x in range(0, 480):
                action = screen.action_at(x, y)
                hits = [name for name, r in zones.items() if screens.inside(r, x, y, 3)]
                assert len(hits) <= 1
                if action is None:
                    assert not hits or hits == ["next"]         # "Next" is off: the word isn't complete
                elif action == ("back",):
                    assert y <= 48 and x <= 80
                elif action[0] == "bit":
                    assert hits == [action[1]]
                else:
                    assert hits == [action[0]]
        dead = [x for x in range(480) if screen.action_at(x, 270) is None
                and screens.KEY_ZERO[2] < x < screens.KEY_ONE[0]]
        assert len(dead) >= 20, "more than 20 px between 0 and 1 do nothing"
        # second review: the gaps as the screen answers them, not as the constants promise
        review = self.bits_screen(12)
        self.type_bits(review, SPEC_12_BITS)
        self.tap(review, screens.KEY_NEXT)
        y = (screens.MAIN_BUTTON[1] + screens.MAIN_BUTTON[3]) // 2
        between = [x for x in range(screens.SIDE_BUTTON[2] + 1, screens.MAIN_BUTTON[0]) if review.action_at(x, y) is None]
        assert len(between) >= 19 and review.action_at(screens.SIDE_BUTTON[2] + 4, y) is None \
            and review.action_at(screens.MAIN_BUTTON[0] - 4, y) is None, "Done / Load into session"
        assert review.action_at(screens.SIDE_BUTTON[2] + 3, y) == ("done",) and review.action_at(screens.MAIN_BUTTON[0] - 3, y) == ("load",)
        self.tap(review, screens.MAIN_BUTTON)
        between = [x for x in range(screens.MAIN_BUTTON[2] + 1, screens.CONFIRM_LOAD[0]) if review.action_at(x, y) is None]
        assert review.mode == "confirm" and len(between) >= 21, "Cancel / Load"
        assert review.action_at(screens.MAIN_BUTTON[2] + 4, y) is None and review.action_at(screens.CONFIRM_LOAD[0] - 4, y) is None
        assert screens.MAIN_BUTTON[0] - screens.SIDE_BUTTON[2] - 6 >= 20
        assert screens.CONFIRM_LOAD[0] - screens.MAIN_BUTTON[2] - 6 >= 20
        assert screens.LEAVE_GO[0] - screens.LEAVE_STAY[2] - 6 >= 20
        # the bit boxes are inside the screen, in order, without touching
        rects = [screens.bit_rect(i) for i in range(11)]
        assert rects[0][0] >= 8 and rects[-1][2] <= 472
        assert all(a[2] < b[0] for a, b in zip(rects, rects[1:]))
        assert rects[4][0] - rects[3][2] > rects[1][0] - rects[0][2], "groups of 4-4-3"
        assert rects[8][0] - rects[7][2] > rects[1][0] - rects[0][2]

    def test_swipes_and_presses_are_not_taps(self):
        screen = self.bits_screen(12)
        x, y = center(screens.KEY_ONE)
        assert screen.handle_touch(TouchEvent(TouchEvent.TYPE__DOWN, x, y)) is None
        assert screen.handle_touch(TouchEvent(TouchEvent.TYPE__UP, x, y, tap=False)) is None
        assert screen.handle_touch(TouchEvent(TouchEvent.TYPE__SWIPE, x, y, direction=TouchEvent.SWIPE__UP)) is None
        assert screen.bits.cur == "" and screen.pending is None

    def test_back_with_bits_typed_asks_first(self):
        """ review of 0047: one tap on Back must not throw the bits away """
        screen = self.bits_screen(12)
        assert screen.apply(("back",)) == RET_CODE__BACK_BUTTON, "nothing typed: nothing to ask"
        for typed in ("1", SPEC_12_BITS[:40], SPEC_12_BITS):
            screen = self.bits_screen(12)
            self.type_bits(screen, typed)
            state = (list(screen.bits.done), screen.bits.cur)
            assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "leave"
            # Back again stays; so does "Stay"; no key of the bits screen works here
            assert self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "bits"
            self.tap(screen, (20, 20))
            for rect in (screens.KEY_ZERO, screens.KEY_ONE, screens.KEY_DELETE, screens.KEY_NEXT):
                assert self.tap(screen, rect) is None
            for stray in (("bit", "1"), ("delete",), ("next",), ("load",), ("confirm",), ("done",), ("page",)):
                assert screen.apply(stray) is screens._STAY and screen.mode == "leave"
            assert self.tap(screen, screens.LEAVE_STAY) is screens._STAY and screen.mode == "bits"
            assert (list(screen.bits.done), screen.bits.cur) == state, "nothing lost"
            self.tap(screen, (20, 20))
            assert self.tap(screen, screens.LEAVE_GO) == RET_CODE__BACK_BUTTON
        # a word reopened with Delete still counts as typed
        screen = self.bits_screen(12)
        self.type_bits(screen, "0" * 11)
        self.tap(screen, screens.KEY_NEXT)
        assert screen.bits.cur == "" and self.tap(screen, (20, 20)) is screens._STAY and screen.mode == "leave"

    def test_same_spot_twice_never_loses_or_loads(self):
        """
        Review of 0047: a second tap on the same spot, with the guard out of the picture.
        For every button, what is under it on the screen it leads to.
        """
        def overlap(a, b, margin=3):
            return not (a[2] + margin < b[0] - margin or b[2] + margin < a[0] - margin
                        or a[3] + margin < b[1] - margin or b[3] + margin < a[1] - margin)

        # "Review" leads to the review: none of its buttons is under it
        assert not overlap(screens.KEY_NEXT, screens.MAIN_BUTTON) and not overlap(screens.KEY_NEXT, screens.SIDE_BUTTON)
        # Back (top left) leads to "Leave?": its buttons are elsewhere, and Back there stays
        for rect in (screens.LEAVE_STAY, screens.LEAVE_GO):
            assert rect[1] > 60
            # "Stay" and "Leave" are where the bits screen has no key
            for key in (screens.KEY_ZERO, screens.KEY_ONE, screens.KEY_DELETE, screens.KEY_NEXT,
                        screens.MAIN_BUTTON, screens.SIDE_BUTTON, screens.CONFIRM_LOAD):
                assert not overlap(rect, key)
        # a grid of points over the whole screen, each tapped twice, from every kind of state
        def snapshot(s):
            return (list(s.bits.done), s.bits.cur, s.mode, s.page, None if s.mnemonic is None else list(s.mnemonic), s.leave_from)

        def restore(s, state):
            s.bits.done, s.bits.cur, s.mode, s.page = list(state[0]), state[1], state[2], state[3]
            s.mnemonic = None if state[4] is None else list(state[4])
            s.pending, s.rearm_guard, s.leave_from = None, False, state[5]

        points = [(x, y) for y in range(2, 320, 5) for x in range(2, 480, 5)]
        for n, bits in ((12, SPEC_12_BITS), (24, "01" * 128)):
            starts = {
                "last word": lambda s: None,
                "review": lambda s: self.tap(s, screens.KEY_NEXT),
                "last page": lambda s: [self.tap(s, screens.KEY_NEXT)] + [self.tap(s, screens.MAIN_BUTTON) for _ in range(n // 12 - 1)],
                "confirm": lambda s: [self.tap(s, screens.KEY_NEXT)] + [self.tap(s, screens.MAIN_BUTTON) for _ in range(n // 12)],
                "leave": lambda s: self.tap(s, (20, 20)),
                "leave from review": lambda s: [self.tap(s, screens.KEY_NEXT)] + [self.tap(s, screens.MAIN_BUTTON) for _ in range(n // 12 - 1)]
                + [self.tap(s, screens.SIDE_BUTTON)],
            }
            for name, prepare in starts.items():
                screen = self.bits_screen(n)
                self.type_bits(screen, bits)
                prepare(screen)
                state = snapshot(screen)
                assert state[2] == {"last word": "bits", "review": "review", "last page": "review",
                                    "confirm": "confirm", "leave": "leave", "leave from review": "leave"}[name]
                left = 0
                for point in points:
                    restore(screen, state)
                    first = self.tap(screen, point)
                    if first is None:
                        continue        # nothing there
                    if first is not screens._STAY:
                        left += 1       # this tap alone left the screen: one deliberate tap on Load or Leave
                        continue
                    second = self.tap(screen, point)
                    assert second is None or second is screens._STAY, (n, name, point, second)
                    if name != "last word":
                        assert screen.bits.entropy_bits() == bits, (n, name, point)
                # only Load (on the confirmation) and Leave (after "Leave?") leave with one tap
                assert (left > 0) == (name in ("confirm", "leave", "leave from review")), (n, name, left)

    def test_guard_starts_again_when_the_buttons_change(self):
        """ review of 0047: the input guard, as for a new screen, on every change of mode or page; never for a bit """
        screen = self.bits_screen(24, fingerprint_fn=lambda words: "0f0f0f0f")
        calls = []
        script = []
        real_show_image = screen.renderer.show_image
        screen.renderer.show_image = lambda *args, **kwargs: calls.append(("frame",))

        def wait_for(keys=[]):
            x, y = script.pop(0)
            code = screen.handle_touch(tap_event(x, y))
            return code if code is not None else HardwareButtonsConstants.KEY_RIGHT

        screen.hw_inputs.wait_for = wait_for
        with patch.object(screen.hw_inputs, "begin_screen", lambda touch_handler=None: calls.append(("begin", touch_handler))), \
                patch.object(screen.hw_inputs, "mark_screen_shown", lambda: calls.append(("shown",))):
            # typing, Delete and Next between words: no guard
            typing = []
            for i, bit in enumerate("01" * 128):
                if i and i % 11 == 0:
                    typing.append(center(screens.KEY_NEXT))
                typing.append(center(screens.KEY_ZERO if bit == "0" else screens.KEY_ONE))
            typing += [center(screens.KEY_DELETE), center(screens.KEY_ONE)]
            script.extend(typing)
            script.append((300, 150))               # nothing there
            script.append(center(screens.KEY_NEXT))             # Review: guard
            script.append(center(screens.MAIN_BUTTON))          # page 2: guard
            script.append(center(screens.MAIN_BUTTON))          # Load into session -> confirmation: guard
            script.append(center(screens.MAIN_BUTTON))          # Cancel: guard
            script.append((20, 20))                             # Back: page 1: guard
            script.append((20, 20))                             # Back: the last word: guard
            script.append((20, 20))                             # Back: Leave?: guard
            script.append(center(screens.LEAVE_STAY))           # Stay: guard
            script.append((20, 20))                             # Leave?: guard
            script.append(center(screens.LEAVE_GO))
            assert screen._run() == RET_CODE__BACK_BUTTON and not script
        begins = [c for c in calls if c[0] == "begin"]
        assert len(begins) == 9 and len([c for c in calls if c[0] == "shown"]) == 9
        assert all(c[1] == screen.handle_touch for c in begins), "the same screen keeps the touch"
        # second review: the guard is set before the new buttons are drawn, and its 400 ms
        # count from the last frame shown (two frames on entering the review: the
        # fingerprint comes with the second)
        kinds = "".join({"begin": "B", "frame": "f", "shown": "S"}[c[0]] for c in calls)
        rearmed = re.findall(r"B[^B]*", kinds[kinds.index("B"):])
        assert [r.rstrip("f") for r in rearmed] == ["BffS"] + ["BfS"] * 8, kinds[-60:]
        assert set(kinds[:kinds.index("B")]) == {"f"}, "typing: frames only, no guard"
        screen.renderer.show_image = real_show_image

    def test_malformed_actions_do_nothing(self):
        screen = self.bits_screen(12)
        self.type_bits(screen, "0101")
        for odd in (None, (), ("bit",), ("bit", "0", "1"), "back", ["back"], ("nonsense",), 5):
            assert screen.apply(odd) is screens._STAY and screen.bits.cur == "0101" and screen.mode == "bits"
        wl = screens.SeedMaxWordListScreen(wordlist=list(WORDLIST))
        for odd in (None, (), ("key",), ("page",), ("mode",), ("page", 5), ("page", "x"), ("mode", "zz"), ("key", "!"), "back"):
            assert wl.apply(odd) is screens._STAY and wl.text == "" and wl.offset == 0 and wl.mode == "az"
        guide = screens.SeedMaxGuideScreen(pages=seedmax_builder.GUIDE_PAGES)
        for odd in (None, (), "next", ("nonsense",)):
            assert guide.apply(odd) is screens._STAY and guide.page == 0

    def test_load_only_from_the_last_page(self):
        rng = random.Random(5)
        screen, expected = self.run_to_load("".join(rng.choice("01") for _ in range(256)))
        assert screen.on_last_page and screen.can_load()
        screen.page = 0
        assert not screen.on_last_page and not screen.can_load()
        screen.mode = "confirm"
        assert screen.apply(("confirm",)) is screens._STAY, "not even from a confirmation, if the page is the first"
        assert screen.action_at(*center(screens.CONFIRM_LOAD)) is None

    def test_run_loop_returns_only_what_apply_returns(self):
        """ display()'s loop: ignored taps and other keys change nothing; Back, then Leave, leaves with BACK """
        screen = self.bits_screen(12)
        script = [(center(screens.KEY_ONE), True), ((240, 150), True), (center(screens.KEY_ZERO), True), ((20, 20), True),
                  (center(screens.LEAVE_GO), True)]

        def wait_for(keys=[]):
            (x, y), _ = script.pop(0)
            code = screen.handle_touch(tap_event(x, y))
            return code if code is not None else HardwareButtonsConstants.KEY_RIGHT

        screen.hw_inputs.wait_for = wait_for
        assert screen._run() == RET_CODE__BACK_BUTTON
        assert screen.bits.cur == "10" and not script


class TestSeedMaxWordList(ScreenTest):

    def screen(self):
        return screens.SeedMaxWordListScreen(wordlist=list(WORDLIST))

    def test_every_row_by_number(self):
        s = self.screen()
        s.apply(("mode", "num"))
        seen = []
        while True:
            seen += s.rows()
            if s.action_at(*center(screens.PAGE_DOWN)) is None:
                break
            assert s.apply(s.action_at(*center(screens.PAGE_DOWN))) is screens._STAY
        assert len(seen) == 2048
        for i, (index, word, bits) in enumerate(seen):
            assert index == i and word == WORDLIST[i]
            assert bits.replace(" ", "") == format(i, "011b") and [len(g) for g in bits.split()] == [4, 4, 3]
        # and back up
        while s.action_at(*center(screens.PAGE_UP)) is not None:
            s.apply(s.action_at(*center(screens.PAGE_UP)))
        assert s.offset == 0

    def test_from_an_index(self):
        for number, first in (("0", 0), ("7", 7), ("0740", 740), ("2047", 2047), ("12", 12)):
            s = self.screen()
            s.apply(("mode", "num"))
            for digit in number:
                assert s.apply(s.action_at(*center(s.keys()[digit]))) is screens._STAY
            assert s.rows()[0][0] == first and s.rows()[0][1] == WORDLIST[first]
        s = self.screen()
        s.apply(("mode", "num"))
        for digit in "2048":
            s.apply(("key", digit))
        assert s.rows() == [] and s.found() == []
        assert s.action_at(*center(s.keys()["1"])) is None, "four digits at most"
        assert s.apply(("key", "1")) is screens._STAY and s.number == "2048"
        s.apply(("key", screens.DELETE))
        assert s.number == "204" and s.rows()[0][0] == 204

    def test_letters_of_every_prefix(self):
        prefixes = {w[:k] for w in WORDLIST for k in range(len(w) + 1)}
        s = self.screen()
        for prefix in sorted(prefixes):
            s.text, s.offset = prefix, 0
            matching = [i for i, w in enumerate(WORDLIST) if w.startswith(prefix)]
            assert s.found() == matching
            live = {w[len(prefix)] for w in WORDLIST if w.startswith(prefix) and len(w) > len(prefix)}
            assert s.live_letters() == live
            keys = s.keys()
            for ch in "abcdefghijklmnopqrstuvwxyz":
                action = s.action_at(*center(keys[ch]))
                assert action == (("key", ch) if ch in live else None)
        # typing a word letter by letter narrows down to it
        for word in ("abandon", "zoo", "frame", "electric"):
            s = self.screen()
            for ch in word:
                assert s.apply(s.action_at(*center(s.keys()[ch]))) is screens._STAY
            assert s.text == word and s.rows()[0][1] == word
        # a dark key does nothing even if its action is forced
        s = self.screen()
        assert s.apply(("key", "x")) is screens._STAY and s.text == ""

    def test_modes_keep_their_own_text_and_only_back_leaves(self):
        s = self.screen()
        for ch in "ele":
            s.apply(("key", ch))
        assert [r[1] for r in s.rows()] == ["electric", "elegant", "element"]
        assert s.apply(s.action_at(*center(screens.MODE_NUM))) is screens._STAY and s.mode == "num"
        s.apply(("key", "5"))
        assert s.rows()[0][0] == 5
        assert s.apply(s.action_at(*center(screens.MODE_AZ))) is screens._STAY and s.text == "ele"
        # every tap on the screen: nothing but Back ever returns
        for y in range(0, 320, 4):
            for x in range(0, 480, 4):
                action = s.action_at(x, y)
                if action is None:
                    continue
                result = s.apply(action)
                assert result is screens._STAY or (result == RET_CODE__BACK_BUTTON and action == ("back",))
        # keys never overlap, in either mode
        for mode in ("az", "num"):
            s.mode = mode
            rects = list(s.keys().values())
            for i, a in enumerate(rects):
                assert 0 <= a[0] and a[2] <= 480 and a[3] <= 320
                for b in rects[i + 1:]:
                    assert a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1]


class TestSeedMaxGuide(ScreenTest):

    @staticmethod
    def text_of(page):
        parts = [page["title"], page.get("lead", ""), page.get("foot", "")] + list(page.get("points", ()))
        parts += [label for label, _value in page.get("rules", ())]
        return " ".join(parts)

    def test_pages_and_buttons(self):
        pages = seedmax_builder.GUIDE_PAGES
        assert len(pages) == 7 and all(isinstance(page, dict) and page["title"] for page in pages)
        s = screens.SeedMaxGuideScreen(pages=pages)
        assert s.action_at(*center(screens.GUIDE_PREV)) is None
        for i in range(len(pages) - 1):
            assert s.page == i and s.page_title() == f"Instructions {i + 1}/7"
            assert s.apply(s.action_at(*center(screens.GUIDE_NEXT))) is screens._STAY
        assert s.apply(s.action_at(*center(screens.GUIDE_PREV))) is screens._STAY and s.page == 5
        s.apply(("next",))
        assert s.apply(s.action_at(*center(screens.GUIDE_NEXT))) == screens.DONE
        assert s.apply(("back",)) == RET_CODE__BACK_BUTTON

    def test_a_new_page_starts_the_input_guard_again(self):
        """ review of 0049: "Done" of the last page is where "Next" is; a double tap on Next must not close page 7 unread """
        s = screens.SeedMaxGuideScreen(pages=seedmax_builder.GUIDE_PAGES)
        assert s.rearm_guard is False
        for _page in range(6):
            s.rearm_guard = False
            assert s.apply(("next",)) is screens._STAY and s.rearm_guard is True
        assert s.page == 6
        s.rearm_guard = False
        assert s.apply(("previous",)) is screens._STAY and s.rearm_guard is True and s.page == 5
        s.page, s.rearm_guard = 0, False
        assert s.apply(("previous",)) is screens._STAY and s.rearm_guard is False and s.page == 0

    def test_order_from_the_best_method_to_the_worst(self):
        pages = seedmax_builder.GUIDE_PAGES
        assert [page["title"] for page in pages] == [
            "Your seed, made by you", "Alone, and on paper", "Two D20 dice", "Two or three D6 dice", "A coin",
            "A single D6", "The fingerprint: test your seed"]
        assert [page.get("badge") for page in pages[2:6]] == [
            ("Best", "best"), ("No D20?", "alt"), ("Slow but sound", "alt"), ("Not advised", "bad")]
        # the rule boxes: which outcome is which bit
        assert [rules for rules in (page.get("rules") for page in pages) if rules] == [
            [("First die higher", "0"), ("Second die higher", "1"), ("Equal", "no bit, roll again")],
            [("First sum higher", "0"), ("Second sum higher", "1"), ("Equal sums", "no bit: two new sums")],
            [("Heads, then tails", "1"), ("Tails, then heads", "0"), ("Two equal faces", "no bit: two new flips")],
            [("Odd: 1, 3, 5", "1"), ("Even: 2, 4, 6", "0")],
        ]
        # the example drawn on the first page is a real word of the list
        bits, index, word = pages[0]["demo"]
        assert len(bits) == 11 and int(bits, 2) == int(index) == 339 and WORDLIST[339] == word == "clerk"

    def test_numbers_of_the_guide(self):
        """ the roll counts printed in the guide, computed """
        pages = seedmax_builder.GUIDE_PAGES
        d20, d6, coin, single, fingerprint = (self.text_of(page) for page in pages[2:])
        ties_d20 = 20 / 400
        assert round(128 / (1 - ties_d20)) == 135
        assert "About 135 rolls for 12 words, twice as many for 24." in d20

        def pairs_of_sums(dice):
            ways = {0: 1}
            for _die in range(dice):
                new = {}
                for total, count in ways.items():
                    for face in range(1, 7):
                        new[total + face] = new.get(total + face, 0) + count
                ways = new
            ties = sum(v * v for v in ways.values()) / (6 ** dice) ** 2
            return 128 / (1 - ties)

        assert round(pairs_of_sums(3)) == 141 and round(pairs_of_sums(2)) == 144
        assert pairs_of_sums(3) < pairs_of_sums(2), "with three dice equal sums are rarer"
        assert "12 words: about 141 pairs of sums with three dice, 144 with two." in d6
        assert "Two new sums for every bit. Two dice are enough; three give fewer equal sums. Always the same dice." in d6
        assert round(128 / 0.5) * 2 == 512, "a fair coin: half of the pairs of flips give a bit"
        assert "About 512 flips for 12 words, twice as many for 24." in coin
        for p_heads in (0.5, 0.6, 0.7):
            valid = 2 * p_heads * (1 - p_heads)         # a pair of flips gives a bit
            assert valid <= 0.5 and (round(2 * 128 / valid) == 512) == (p_heads == 0.5)
        # 12 words: 11 x 11 + 7 = 128 bits from the user
        assert 11 * 11 + 7 == 128 and 23 * 11 + 3 == 256
        # the rules without which the bits are not independent
        # (review of 0049: chained comparisons, or one extra throw after a tie, give biased or dependent bits)
        assert "two new flips for every bit" in coin and "Two new sums for every bit" in d6
        assert pages[3]["rules"][2] == ("Equal sums", "no bit: two new sums") and pages[4]["rules"][2] == ("Two equal faces", "no bit: two new flips")
        # two different dice are not covered by the theorem: the page must say on which condition
        assert "if both behave alike" in d20
        first_higher = sum(1 for a in range(1, 21) for b in range(1, 21) if a > b)
        second_higher = sum(1 for a in range(1, 21) for b in range(1, 21) if b > a)
        assert first_higher == second_higher == 190
        # the single die is there, last of the methods, with the reason not to use it
        assert "one roll, one bit" in single and "Why not: no die is perfect" in single
        # what cancels a flaw, said as it is: the sums and the coin always, two D20 only if alike
        assert "The sums of D6 and the coin cancel any flaw; the two D20 do if they are alike." in single
        text = " ".join(self.text_of(page) for page in pages)
        assert "1 = 00" not in text and "two bits" not in text
        # the seed builder exists so that bits are not kept on paper: the guide never says to keep them
        assert "its on paper" not in text and "Write each word on paper as soon as its 11 bits are complete" in text
        assert "First test the seed (last page), then make the backup on metal." in text
        # the fingerprint: 8 hexadecimal characters, and the test comes before metal and before funds
        assert "8 characters computed from the seed" in fingerprint
        # the fingerprint depends on the passphrase too (review of 0049)
        assert "A passphrase changes the fingerprint: test with it too." in fingerprint
        assert Seed(SPEC_12_WORDS).get_fingerprint() != Seed(SPEC_12_WORDS, passphrase="x").get_fingerprint()
        assert "Do it before the metal backup and before you receive any funds." in fingerprint


class TestSeedMaxBuilderFlows(FlowTest):
    """ the Controller's real routing and back stack, screens mocked """
    TOOLS = seedmax_tools.SeedMaxToolsMenuView
    MENU = seedmax_builder.SeedMaxBuilderMenuView
    BITS = seedmax_builder.SeedMaxBuilderBitsView

    def to_menu(self):
        return [FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
                FlowStep(self.TOOLS, button_data_selection=self.TOOLS.BUILDER)]

    def to_bits(self, choice):
        return self.to_menu() + [FlowStep(self.MENU, button_data_selection=choice)]

    def test_tools_to_seed_builder_and_its_entries(self):
        for entry, view in ((self.MENU.GUIDE, seedmax_builder.SeedMaxEntropyGuideView),
                            (self.MENU.TWELVE, self.BITS),
                            (self.MENU.TWENTY_FOUR, self.BITS),
                            (self.MENU.WORDLIST, seedmax_builder.SeedMaxWordListView)):
            self.run_sequence(self.to_menu() + [FlowStep(self.MENU, button_data_selection=entry), FlowStep(view)])
        assert not hasattr(self.TOOLS, "KEYBOARD") and not hasattr(self.MENU, "CALC"), \
            "Calc 12th/24th word is in Load a seed (0049)"
        assert not hasattr(seedmax_builder, "SeedMaxBuilderLengthView"), "12 / 24 words are entries of the menu (0049)"

    def test_the_menus_as_shown(self):
        """ 0049: the order of Tools and of Seed builder """
        shown = {}

        def keep(name):
            def before(view):
                real = view.run_screen

                def spy(Screen_cls, **kwargs):
                    shown[name] = [b.button_label for b in kwargs["button_data"]]
                    return real(Screen_cls, **kwargs)
                view.run_screen = spy
            return before

        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            FlowStep(self.TOOLS, before_run=keep("tools"), button_data_selection=self.TOOLS.BUILDER),
            FlowStep(self.MENU, before_run=keep("builder"), screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(self.TOOLS),
        ])
        assert shown["tools"] == ["Address explorer", "Verify address", "Seed builder", "BIP-85 child seed",
                                  "Multisig coordinator"]
        assert shown["builder"] == ["Instructions", "12-word seed", "24-word seed", "BIP-39 word list"]

    def test_menu_choices_outside_the_list_are_back(self):
        for odd in (4, 99, -1, True, RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON):
            self.run_sequence(self.to_menu() + [FlowStep(self.MENU, screen_return_value=odd), FlowStep(self.TOOLS)])
        for odd in (None, True, False, 1.0, "0", [0], -1, 4):
            assert seedmax_builder._choice(odd, 4) is None
        assert [seedmax_builder._choice(i, 4) for i in range(4)] == [0, 1, 2, 3]

    def test_word_count_follows_the_entry(self):
        self.run_sequence(self.to_menu() + [
            FlowStep(self.MENU, button_data_selection=self.MENU.GUIDE),
            FlowStep(seedmax_builder.SeedMaxEntropyGuideView, screen_return_value=screens.DONE),
            FlowStep(self.MENU, button_data_selection=self.MENU.TWENTY_FOUR),
            FlowStep(self.BITS, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(self.MENU),
        ])
        for choice, n in ((self.MENU.TWELVE, 12), (self.MENU.TWENTY_FOUR, 24)):
            seen = {}

            def before(view):
                seen["n"] = view.word_count

            self.run_sequence(self.to_bits(choice) + [
                FlowStep(self.BITS, before_run=before, screen_return_value=RET_CODE__BACK_BUTTON),
                FlowStep(self.MENU),
            ])
            assert seen["n"] == n

    def test_load_becomes_the_pending_seed_and_then_a_seed(self):
        controller = self.controller

        def half_done_flow(view):
            # left behind by something else while the bits were typed
            controller.resume_main_flow = "something half-done"
            controller.address_explorer_data = {"x": 1}
            controller.unverified_address = {"address": "bc1q"}

        def load(words, choice):
            self.run_sequence(self.to_bits(choice) + [
                FlowStep(self.BITS, before_run=half_done_flow, screen_return_value=list(words)),
                FlowStep(seed_views.SeedFinalizeView, button_data_selection=seed_views.SeedFinalizeView.FINALIZE),
                FlowStep(seed_views.SeedOptionsView),
            ])

        load(SPEC_12_WORDS, self.MENU.TWELVE)
        assert [s.mnemonic_list for s in controller.storage.seeds] == [SPEC_12_WORDS]
        assert controller.storage.seeds[0].get_fingerprint() == SPEC_12_FINGERPRINT
        assert controller.storage.pending_seed is None
        assert controller.resume_main_flow is None and controller.address_explorer_data is None
        assert controller.unverified_address is None
        assert all(d.View_cls not in (self.BITS, self.MENU) for d in controller.back_stack), \
            "Back never leads to the words"
        # the same seed again is not added twice
        load(SPEC_12_WORDS, self.MENU.TWELVE)
        assert len(controller.storage.seeds) == 1
        load(SPEC_24_WORDS, self.MENU.TWENTY_FOUR)
        assert controller.storage.seeds[1].mnemonic_list == SPEC_24_WORDS
        assert controller.storage.seeds[1].get_fingerprint() == SPEC_24_FINGERPRINT

    def test_finalize_clears_the_history(self):
        from seedsigner.views.view import Destination
        view = self.BITS(word_count=12)
        view.run_screen = lambda *args, **kwargs: list(SPEC_12_WORDS)
        destination = view.run()
        assert destination == Destination(seed_views.SeedFinalizeView, clear_history=True) and destination.clear_history
        assert view.screen is None, "the View doesn't keep the screen that held the bits"
        self.controller.storage.pending_seed = None

    def test_done_and_back_load_nothing(self):
        controller = self.controller
        self.run_sequence(self.to_bits(self.MENU.TWELVE) + [
            FlowStep(self.BITS, screen_return_value=screens.DONE),
            FlowStep(self.MENU, screen_return_value=RET_CODE__BACK_BUTTON),
            FlowStep(MainMenuView),
        ])
        assert controller.storage.seeds == [] and controller.storage.pending_seed is None

    def test_what_is_not_a_seed_of_this_length_is_not_loaded(self):
        from seedsigner.views.view import BackStackView
        controller = self.controller
        bad = [None, True, False, 0, 1, "", "clerk frown", " ".join(SPEC_12_WORDS), tuple(SPEC_12_WORDS),
               list(SPEC_12_WORDS[:11]), list(SPEC_24_WORDS), list(SPEC_12_WORDS[:11]) + ["bitcoin"],
               [], RET_CODE__BACK_BUTTON, RET_CODE__POWER_BUTTON]
        for result in bad:
            view = self.BITS(word_count=12)
            view.run_screen = lambda *args, **kwargs: result
            assert view.run().View_cls is BackStackView, repr(result)
            assert controller.storage.seeds == [] and controller.storage.pending_seed is None
        view = self.BITS(word_count=24)
        view.run_screen = lambda *args, **kwargs: list(SPEC_12_WORDS)
        assert view.run().View_cls is BackStackView and controller.storage.pending_seed is None
        assert self.BITS(word_count=18).word_count == 12
        # words with a wrong checksum never become a seed: SeedSigner's Seed refuses them
        view = self.BITS(word_count=12)
        view.run_screen = lambda *args, **kwargs: list(SPEC_12_WORDS[:11]) + ["zoo"]
        assert view.run().View_cls is BackStackView and controller.storage.pending_seed is None

    def test_word_list_and_guide_only_go_back(self):
        from seedsigner.views.view import BackStackView
        for entry, view_cls in ((self.MENU.WORDLIST, seedmax_builder.SeedMaxWordListView),
                                (self.MENU.GUIDE, seedmax_builder.SeedMaxEntropyGuideView)):
            for result in (RET_CODE__BACK_BUTTON, screens.DONE, 0):
                self.run_sequence(self.to_menu() + [
                    FlowStep(self.MENU, button_data_selection=entry),
                    FlowStep(view_cls, screen_return_value=result),
                    FlowStep(self.MENU),
                ])
            for result in (None, True, list(SPEC_12_WORDS), "anything"):
                view = view_cls()
                view.run_screen = lambda *args, **kwargs: result
                assert view.run().View_cls is BackStackView
        assert self.controller.storage.seeds == [] and self.controller.storage.pending_seed is None


class TestSeedMaxBuilderEndToEnd(ScreenTest):
    """ the real View with the real screen, taps in, a pending seed out; nothing written, nothing logged """

    def test_taps_to_pending_seed(self, caplog):
        from seedsigner.views.view import Destination
        rng = random.Random(2026)
        controller = self.controller
        for n, total in ((12, 128), (24, 256)):
            bits = "".join(rng.choice("01") for _ in range(total))
            expected = reference_mnemonic(bits)
            taps = []
            for i, bit in enumerate(bits):
                if i and i % 11 == 0:
                    taps.append(center(screens.KEY_NEXT))
                taps.append(center(screens.KEY_ZERO if bit == "0" else screens.KEY_ONE))
            taps.append(center(screens.KEY_NEXT))                       # Review
            taps += [center(screens.MAIN_BUTTON)] * (n // 12 - 1)       # the pages
            taps += [center(screens.MAIN_BUTTON), center(screens.CONFIRM_LOAD)]    # Load into session, Load
            holder = {}
            orig_post_init = screens.SeedMaxBitsScreen.__post_init__

            def post_init(screen):
                orig_post_init(screen)
                holder["screen"] = screen

                def wait_for(keys=[]):
                    x, y = taps.pop(0)
                    code = screen.handle_touch(tap_event(x, y))
                    assert code is not None, "every tap of this script means something"
                    return code
                screen.hw_inputs.wait_for = wait_for

            writes = []
            real_open = open

            def spy_open(file, mode="r", *args, **kwargs):
                if any(c in mode for c in "wax+"):
                    writes.append(file)
                return real_open(file, mode, *args, **kwargs)

            controller.storage.pending_seed = None
            caplog.clear()
            with caplog.at_level(logging.DEBUG), patch("builtins.open", spy_open), \
                    patch.object(screens.SeedMaxBitsScreen, "__post_init__", post_init):
                view = seedmax_builder.SeedMaxBuilderBitsView(word_count=n)
                destination = view.run()
            assert destination == Destination(seed_views.SeedFinalizeView, clear_history=True) and destination.clear_history
            assert holder["screen"] is not None and view.screen is None, "the View let go of the screen that held the bits"
            assert not taps and writes == []
            assert controller.storage.pending_seed.mnemonic_list == expected
            assert holder["screen"].fingerprint == Seed(expected).get_fingerprint()
            logged = caplog.text
            assert " ".join(expected) not in logged and bits not in logged
            for i in range(0, total - 11, 11):
                assert bits[i:i + 11] not in logged
            assert not any(len(w) > 4 and w in logged for w in expected)
            controller.storage.pending_seed = None

    def test_view_lets_go_of_the_screen_when_it_raises(self):
        import pytest
        holder = {}
        orig_post_init = screens.SeedMaxBitsScreen.__post_init__

        def post_init(screen):
            orig_post_init(screen)
            holder["screen"] = screen

            def wait_for(keys=[]):
                raise RuntimeError("panel gone")
            screen.hw_inputs.wait_for = wait_for

        view = seedmax_builder.SeedMaxBuilderBitsView(word_count=12)
        with patch.object(screens.SeedMaxBitsScreen, "__post_init__", post_init), pytest.raises(RuntimeError):
            view.run()
        assert holder["screen"] is not None and view.screen is None
        assert self.controller.storage.pending_seed is None

    def test_the_new_files_have_no_way_to_write_or_log(self):
        for path in ("src/seedsigner/gui/screens/seedmax_builder.py", "src/seedsigner/views/seedmax_builder.py"):
            source = open(os.path.join(ROOT, path)).read()
            for banned in (r"\blogging\b", r"\blogger\b", r"\bprint\(", r"\bopen\(", r"\bimport os\b", r"\bimport random\b", r"\brandom\.",
                           r"\bsecrets\b", r"urandom", r"subprocess", r"socket", r"pickle", r"\beval\(", r"\bexec\("):
                assert not re.search(banned, source), (path, banned)


def test_seedmax_builder_render():
    """ the screens really drawn, on a 480x320 canvas with the image's fonts (own interpreter) """
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    result = subprocess.run([sys.executable, os.path.join(HERE, "seedmax_builder_render.py")],
                            capture_output=True, text=True, env=env, timeout=300, cwd=ROOT)
    print(result.stdout)
    assert result.returncode == 0, result.stdout + result.stderr
