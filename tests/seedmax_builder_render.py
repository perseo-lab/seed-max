"""
Seed Max 0047: Seed builder, really drawn. Run in its own interpreter by
tests/test_seedmax_builder.py (hardware modules are replaced by mocks here), on a 480x320
canvas with the fonts of the image.

What is checked:
* the bits: a typed box shows its bit, an empty one nothing; the checksum boxes are
  dashed and filled only when the last word is complete; index and word appear only
  with the 11 bits;
* the review: every word of the wordlist fits its cell next to its number and index;
  "Weak entropy" in red with "Load into session" off; the fingerprint line;
* the word list: the longest words don't run into their bits; dark keys are dark;
* the guide: every page fits above the buttons, every line inside the screen.
"""
import sys
import threading
from unittest.mock import MagicMock

sys.modules["RPi"] = MagicMock()
sys.modules["RPi.GPIO"] = MagicMock()
sys.modules["spidev"] = MagicMock()
sys.modules["seedsigner.hardware.microsd"] = MagicMock()

from PIL import Image, ImageDraw

from seedsigner.gui.renderer import Renderer


class TestRenderer(Renderer):
    @classmethod
    def configure_instance(cls):
        renderer = cls.__new__(cls)
        cls._instance = renderer
        renderer.canvas_width, renderer.canvas_height = 480, 320
        renderer.canvas = Image.new("RGB", (480, 320))
        renderer.draw = ImageDraw.Draw(renderer.canvas)
        renderer.lock = threading.Lock()
        renderer.disp = MagicMock()

    def show_image(self, *args, **kwargs):
        pass


TestRenderer.configure_instance()
Renderer.get_instance = classmethod(lambda cls: TestRenderer._instance)

from seedsigner.gui.components import GUIConstants
from seedsigner.gui.screens import seedmax_builder as sb
from seedsigner.gui.screens.seedmax_words import PAD, PANEL, STATUS_Y, W, cell_rect
from seedsigner.models.seed import Seed
from seedsigner.views import seedmax_builder as vb

R = TestRenderer._instance
WL = Seed.get_wordlist()
failures = []

SPEC_12_BITS = ("00101010011" "01011101100" "00011010111" "01000100100" "10000111101" "01101011100"
                "11011111111" "10111001010" "01111001110" "01110111101" "10100000110" "0101110")


def check(condition, message):
    print(("ok    " if condition else "FAIL  ") + message)
    if not condition:
        failures.append(message)


def rgb(hex_color):
    return tuple(int(hex_color[i:i + 2], 16) for i in (1, 3, 5))


def near(pixel, color, tolerance=40):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel, rgb(color)))


def count(rect, color, inset=0):
    x1, y1, x2, y2 = rect
    return sum(1 for y in range(y1 + inset, y2 - inset + 1) for x in range(x1 + inset, x2 - inset + 1)
               if near(R.canvas.getpixel((x, y)), color))


def paneled(rect):
    """ a typed or empty box has the panel fill; a checksum box has none """
    return R.canvas.getpixel((rect[0] + 4, rect[1] + 4)) == rgb(PANEL)


def top_edge(rect, color):
    return sum(1 for x in range(rect[0], rect[2] + 1) if near(R.canvas.getpixel((x, rect[1])), color))


def tap(screen, rect):
    action = screen.action_at((rect[0] + rect[2]) // 2, (rect[1] + rect[3]) // 2)
    assert action is not None, rect
    return screen.apply(action)


def bits_screen(n):
    return sb.SeedMaxBitsScreen(word_count=n, wordlist=WL, final_word_fn=vb.final_word,
                                fingerprint_fn=lambda words: Seed(list(words)).get_fingerprint())


def feed(screen, bits):
    for bit in bits:
        if screen.bits.complete:
            tap(screen, sb.KEY_NEXT)
        tap(screen, sb.KEY_ZERO if bit == "0" else sb.KEY_ONE)


def test_bits():
    s = bits_screen(12)
    s._render()
    check(all(count(sb.bit_rect(i), GUIConstants.BODY_FONT_COLOR, inset=4) == 0 for i in range(11)), "no bit typed: empty boxes")
    check(count((0, 150, 479, 200), GUIConstants.ACCENT_COLOR) == 0, "no index before the 11 bits")
    check(s.top_nav.text == "Word 1 of 12", f"title: {s.top_nav.text}")
    feed(s, SPEC_12_BITS[:7])
    s._render()
    typed = [count(sb.bit_rect(i), GUIConstants.BODY_FONT_COLOR, inset=4) for i in range(11)]
    check(all(n > 20 for n in typed[:7]) and all(n == 0 for n in typed[7:]), f"7 bits typed, 7 boxes filled: {typed}")
    check(count((0, 150, 479, 200), GUIConstants.ACCENT_COLOR) == 0, "7 bits: still no index")
    check(count(sb.KEY_NEXT, GUIConstants.ACCENT_COLOR, inset=6) == 0, "Next is off until the word is complete")
    feed(s, SPEC_12_BITS[7:11])
    s._render()
    check(count((0, 150, 479, 200), GUIConstants.ACCENT_COLOR) > 100, "11 bits: index drawn")
    check(count(sb.KEY_NEXT, GUIConstants.ACCENT_COLOR, inset=6) > 1000, "Next is on")
    check(count(sb.KEY_ZERO, GUIConstants.BODY_FONT_COLOR, inset=6) == 0, "0 and 1 are off on a complete word")

    feed(s, SPEC_12_BITS[11:121])
    tap(s, sb.KEY_NEXT)
    s._render()
    check(s.top_nav.text == "Word 12 of 12", f"title: {s.top_nav.text}")
    accent = GUIConstants.ACCENT_COLOR
    boxes = [sb.bit_rect(i) for i in range(11)]
    check(all(paneled(r) for r in boxes[:7]) and not any(paneled(r) for r in boxes[7:]),
          "last word: 7 boxes to type in, 4 checksum boxes without panel")
    edges = [top_edge(r, accent) for r in boxes[7:]]
    width = sb.CELL_W + 1
    check(all(0.3 * width < e < 0.8 * width for e in edges), f"checksum boxes are dashed ({edges} of {width} px lit on the top edge)")
    check(all(count(r, accent, inset=4) == 0 for r in boxes[7:]), "checksum boxes empty until the 7 bits are typed")
    feed(s, SPEC_12_BITS[121:])
    s._render()
    filled = [count(r, accent, inset=4) for r in boxes[7:]]
    check(all(n > 20 for n in filled), f"checksum bits shown in the dashed boxes, in the accent colour: {filled}")
    check(all(count(r, GUIConstants.BODY_FONT_COLOR, inset=4) > 20 for r in boxes[:7]), "the 7 typed bits are still there")
    check(s.bits.shown_bits() == "01011100100" and s.bits.current_index() == 740, "frame = 0740")

    s24 = bits_screen(24)
    feed(s24, "10" * 126 + "1")
    tap(s24, sb.KEY_NEXT)
    s24._render()
    boxes24 = [paneled(sb.bit_rect(i)) for i in range(11)]
    check(boxes24 == [True] * 3 + [False] * 8, f"24 words: 3 boxes to type in, 8 checksum boxes: {boxes24}")

    leave = bits_screen(12)
    feed(leave, "0110101")
    leave.apply(("back",))
    leave._render()
    check(leave.mode == "leave" and count(sb.LEAVE_STAY, accent, inset=6) > 5000, "Leave?: Stay is the accent button")
    check(count(sb.LEAVE_GO, accent, inset=6) == 0, "Leave?: Leave is not")
    check(count((0, 225, 479, 319), GUIConstants.BODY_FONT_COLOR) == 0 and count((0, 225, 479, 319), accent) == 0,
          "Leave?: nothing drawn where the keys of the bits screen are")
    return s


def test_review(s):
    tap(s, sb.KEY_NEXT)
    s._render()
    check(s.mode == "review" and s.top_nav.text == "Your 12 words", f"review: {s.top_nav.text}")
    check(count((0, STATUS_Y - 9, 479, STATUS_Y + 9), GUIConstants.SUCCESS_COLOR) > 50, "Checksum OK in green")
    check(s.after_render() and s.fingerprint == "39d92ab1", f"fingerprint {s.fingerprint}")
    s._render()
    check(count((sb.KEY_NEXT[0] - 3, sb.KEY_NEXT[1] - 3, 479, 319), GUIConstants.BODY_FONT_COLOR) == 0
          and count((sb.KEY_NEXT[0] - 3, 262, 479, 319), GUIConstants.ACCENT_COLOR) == 0,
          "review: nothing drawn where the Review key was")
    check(count(sb.MAIN_BUTTON, GUIConstants.ACCENT_COLOR, inset=6) > 5000, "Load into session is on")
    # every word fits its cell between its number and its index
    d = R.draw
    rect = cell_rect(0, 12)
    room = rect[2] - rect[0] - 34 - 36
    index_width = d.textlength("2047", font=s.font(13, bold=False, mono=True))
    worst = max(WL, key=lambda w: d.textlength(w, font=s.font(20, mono=True)))
    sizes = set()
    overflow = []
    for word in WL:
        f = s.fit(word, 20, room, mono=True)
        sizes.add(f.size)
        if d.textlength(word, font=f) > room or rect[0] + 34 + d.textlength(word, font=f) > rect[2] - 5 - index_width:
            overflow.append(word)
    check(not overflow, f"all 2048 words fit a review cell (widest: {worst}; sizes used {sorted(sizes)}): {overflow[:5]}")
    check(min(sizes) >= 16, f"no word smaller than 16 px: {sorted(sizes)}")

    tap(s, sb.MAIN_BUTTON)
    s._render()
    check(s.mode == "confirm" and s.top_nav.text == "Load seed", "confirmation")
    check(count(sb.MAIN_BUTTON, GUIConstants.ACCENT_COLOR, inset=6) == 0 and count(sb.CONFIRM_LOAD, GUIConstants.ACCENT_COLOR, inset=6) > 2000,
          "where Load into session was: Cancel (not the accent button); Load has its own spot")
    check(count(sb.SIDE_BUTTON, GUIConstants.BODY_FONT_COLOR, inset=2) == 0, "confirmation: nothing where Done was")

    tap(s, sb.MAIN_BUTTON)      # Cancel: the review again
    tap(s, sb.SIDE_BUTTON)      # Done: asks first
    s._render()
    check(s.mode == "leave" and s.leave_from == "review" and s.top_nav.text == "Your 12 words", "Done: Leave? over the review's title")
    check(count(sb.LEAVE_STAY, GUIConstants.ACCENT_COLOR, inset=6) > 5000 and count(sb.LEAVE_GO, GUIConstants.ACCENT_COLOR, inset=6) == 0,
          "Done: Stay is the accent button, Leave is not")
    check(count((0, 225, 479, 319), GUIConstants.BODY_FONT_COLOR) == 0 and count((0, 225, 479, 319), GUIConstants.ACCENT_COLOR) == 0,
          "Done: nothing drawn where the buttons of the review are")

    weak = bits_screen(12)
    feed(weak, "0" * 128)
    tap(weak, sb.KEY_NEXT)
    weak._render()
    check(count((0, STATUS_Y - 9, 479, STATUS_Y + 9), GUIConstants.ERROR_COLOR) > 50, "Weak entropy in red")
    check(count(sb.MAIN_BUTTON, GUIConstants.ACCENT_COLOR, inset=6) == 0, "weak: Load into session is off")

    s24 = bits_screen(24)
    feed(s24, "0110" * 64)
    tap(s24, sb.KEY_NEXT)
    s24._render()
    check(s24.top_nav.text == "24 words · 1 of 2" and len(s24.page_words()) == 12, f"24 words, page 1: {s24.top_nav.text}")
    tap(s24, sb.MAIN_BUTTON)
    s24._render()
    check(s24.top_nav.text == "24 words · 2 of 2" and s24.page_words()[0][0] == 13, "24 words, page 2 starts at 13")


def test_word_list():
    s = sb.SeedMaxWordListScreen(wordlist=WL)
    s._render()
    d = R.draw
    f_word, f_bits = s.font(20, mono=True), s.font(15, bold=False, mono=True)
    bits_left = sb.ROW_RIGHT - 10 - d.textlength("0000 0000 000", font=f_bits)
    widest = max(d.textlength(w, font=f_word) for w in WL)
    check(PAD + 70 + widest < bits_left - 8, f"the widest word ends {bits_left - (PAD + 70 + widest):.0f} px before its bits")
    keys = s.keys()
    check(count(keys["x"], GUIConstants.BODY_FONT_COLOR, inset=4) == 0, "no word starts with x: dark key")
    check(count(keys["a"], GUIConstants.BODY_FONT_COLOR, inset=4) > 10, "a is lit")
    for ch in "ele":
        s.apply(("key", ch))
    s._render()
    lit = sorted(k for k, r in s.keys().items() if k != sb.DELETE and count(r, GUIConstants.BODY_FONT_COLOR, inset=4) > 10)
    check(lit == ["c", "g", "m", "p", "v"], f"after 'ele' only c g m p v are lit: {lit}")
    s.apply(("mode", "num"))
    for digit in "2045":
        s.apply(("key", digit))
    s._render()
    check([r[1] for r in s.rows()] == ["zero", "zone", "zoo"], "from 2045: zero zone zoo")
    check(all(r[3] <= 312 for r in s.keys().values()), "the keypad is inside the screen")


def test_guide():
    s = sb.SeedMaxGuideScreen(pages=vb.GUIDE_PAGES)
    d = R.draw
    f = s.font(sb.GUIDE_FONT, bold=False)
    check(len(vb.GUIDE_PAGES) == 7, "guide: seven pages")
    real_text = d.text
    for page, data in enumerate(vb.GUIDE_PAGES):
        n = page + 1
        s.page = page
        seen = []
        d.text = lambda xy, text, *a, **k: (seen.append((xy, str(text))), real_text(xy, text, *a, **k))[1]
        try:
            s._render()
        finally:
            d.text = real_text
        # what is drawn, not only what is laid out: the foot, and each rule with its own bit on its own row
        if data.get("foot"):
            check(data["foot"] in [t for _xy, t in seen], f"guide {n}: the foot is drawn")
        for label, value in data.get("rules", ()):
            row = [xy[1] for xy, t in seen if t == label]
            same_row = [t for xy, t in seen if row and xy[1] == row[0] and t != label]
            check(len(row) == 1 and (value in same_row) and ({"0", "1"} - {value}).isdisjoint(same_row) if value in ("0", "1") else value in same_row,
                  f"guide {n}: '{label}' is drawn with '{value}' on its row: {same_row}")
        bottom = s.page_bottom(page)
        check(bottom <= sb.GUIDE_BOTTOM, f"guide {n}: content ends at {bottom} (limit {sb.GUIDE_BOTTOM}, buttons from {sb.GUIDE_PREV[1]})")
        layout = s.layout(page)
        expected = ((["demo"] if data.get("demo") else []) + (["lead"] if data.get("lead") else [])
                    + (["rules"] if data.get("rules") else []) + ["point"] * len(data.get("points", ()))
                    + (["foot"] if data.get("foot") else []))
        check([kind for kind, _y, _c in layout] == expected, f"guide {n}: every part is laid out, in order")
        check([y for _k, y, _c in layout] == sorted(y for _k, y, _c in layout) and layout[0][1] == sb.GUIDE_TOP,
              f"guide {n}: top to bottom from {sb.GUIDE_TOP}")
        for kind, _y, content in layout:
            if kind == "lead":
                check(max(d.textlength(line, font=f) for line in content) <= W - 2 * PAD, f"guide {n}: lead inside the screen")
                check(" ".join(content) == " ".join(data["lead"].split()), f"guide {n}: lead, no word lost in wrapping")
            elif kind == "point":
                check(max(d.textlength(line, font=f) for line in content) <= W - PAD - sb.GUIDE_TEXT_X, f"guide {n}: point inside the screen")
            elif kind == "rules":
                for label, value in content:
                    if value in ("0", "1"):
                        right = d.textlength(value, font=s.font(19, mono=True)) + 20 + d.textlength("bit", font=s.font(12, bold=False))
                    else:
                        right = d.textlength(value, font=s.font(14, bold=False))
                    check(d.textlength(label, font=s.font(15)) + right + 12 + 14 + 16 <= W - 2 * PAD,
                          f"guide {n}: rule '{label}' and its bit don't touch")
                bits = [v for _l, v in content if v in ("0", "1")]
                check(sorted(bits) == ["0", "1"], f"guide {n}: one outcome for 0 and one for 1")
            elif kind == "foot":
                check(s.fit(content[0], 14, W - 2 * PAD, bold=False).size >= 12, f"guide {n}: foot readable")
        points = [c for k, _y, c in layout if k == "point"]
        check([" ".join(c) for c in points] == [" ".join(t.split()) for t in data.get("points", ())],
              f"guide {n}: points, no word lost in wrapping")
        room = W - 2 * PAD
        if data.get("badge"):
            room -= d.textlength(data["badge"][0].upper(), font=s.font(11)) + 16 + 8
        check(s.fit(data["title"], 19, room).size >= 16, f"guide {n}: heading fits next to its badge")
        check(s.top_nav.text == f"Instructions {n}/7", f"guide {n}: title {s.top_nav.text}")
        # nothing drawn between the text and the buttons
        strip = count((0, sb.GUIDE_BOTTOM + 1, 479, sb.GUIDE_PREV[1] - 2), GUIConstants.BODY_FONT_COLOR)
        check(strip == 0, f"guide {n}: clear above the buttons")
    # the example of the first page: 11 boxes, the index and the word of the list
    bits, index, word = vb.GUIDE_PAGES[0]["demo"]
    check(len(bits) == 11 and set(bits) <= {"0", "1"} and WL[int(bits, 2)] == word and f"{int(bits, 2):04d}" == index,
          f"guide 1: the example is the word list's ({bits} = {index} = {word})")
    check(PAD + 11 * 23 + 12 + 84 + d.textlength(word, font=s.font(17)) <= W - PAD, "guide 1: the example fits the line")
    # the page of the single die is marked in the warning colour
    s.page = 5
    s._render()
    check(count((W - PAD - 120, sb.GUIDE_HEAD_Y - 11, W - PAD, sb.GUIDE_HEAD_Y + 11), GUIConstants.DIRE_WARNING_COLOR) > 20,
          "guide 6: 'Not advised' in the warning colour")


def test_drawn_text():
    """
    Review of 0047: the strings really drawn, where they are drawn, against a BIP-39
    written here (hashlib + the wordlist): the bits in their boxes, index and word, the
    cells of the review with number, word and index, both pages, the fingerprint.
    """
    import hashlib
    import random

    drawn = []
    real_text = R.draw.text

    def recording_text(xy, text, *args, **kwargs):
        drawn.append((round(xy[0]), round(xy[1]), str(text)))
        return real_text(xy, text, *args, **kwargs)

    def reference(bits):
        entropy = int(bits, 2).to_bytes(len(bits) // 8, "big")
        checksum = format(int.from_bytes(hashlib.sha256(entropy).digest(), "big"), "0256b")[:len(bits) // 32]
        full = bits + checksum
        return [full[i:i + 11] for i in range(0, len(full), 11)]

    def frame(screen):
        drawn.clear()
        screen._render()
        return list(drawn)

    def at(texts, rect):
        return [s for x, y, s in texts if rect[0] <= x <= rect[2] and rect[1] <= y <= rect[3]]

    R.draw.text = recording_text
    rng = random.Random(1147)
    problems = []
    frames = 0
    try:
        for n, total in ((12, 128), (24, 256)) * 6:
            bits = "".join(rng.choice("01") for _ in range(total))
            groups = reference(bits)
            words = [WL[int(g, 2)] for g in groups]
            s = bits_screen(n)
            for position, group in enumerate(groups):
                last = position == n - 1
                typed = group[:sb.user_bits_of_last_word(n)] if last else group
                for k, bit in enumerate(typed):
                    tap(s, sb.KEY_ZERO if bit == "0" else sb.KEY_ONE)
                    texts = frame(s)
                    frames += 1
                    complete = k == len(typed) - 1
                    expected_boxes = group if (complete and last) else typed[:k + 1]
                    boxes = ["".join(at(texts, sb.bit_rect(i))) for i in range(11)]
                    if boxes != list(expected_boxes) + [""] * (11 - len(expected_boxes)):
                        problems.append(("boxes", n, position, k, boxes))
                    line = at(texts, (0, sb.RESULT_Y - 2, 479, sb.RESULT_Y + 2))
                    expected_line = [f"{int(group, 2):04d}", words[position]] if complete else ["- - - -"]
                    if line != expected_line:
                        problems.append(("index and word", n, position, k, line, expected_line))
                    if s.top_nav.text != f"Word {position + 1} of {n}":
                        problems.append(("title", n, position, s.top_nav.text))
                tap(s, sb.KEY_NEXT)
            s.after_render()
            fingerprint = Seed(words).get_fingerprint()
            for page in range(n // 12):
                texts = frame(s)
                frames += 1
                for slot in range(12):
                    number = page * 12 + slot + 1
                    cell = at(texts, cell_rect(slot, 12))
                    if cell != [str(number), words[number - 1], f"{int(groups[number - 1], 2):04d}"]:
                        problems.append(("review cell", n, page, slot, cell))
                status = at(texts, (0, STATUS_Y - 2, 479, STATUS_Y + 2))
                expected_status = [f"Checksum OK · fingerprint {fingerprint}"] if page == n // 12 - 1 else [f"Words 1-12 of {n}"]
                if status != expected_status:
                    problems.append(("status", n, page, status))
                tap(s, sb.MAIN_BUTTON)
            texts = frame(s)
            frames += 1
            if s.mode != "confirm" or f"{n} words · {fingerprint}" not in [t for _x, _y, t in texts]:
                problems.append(("confirmation", n, [t for _x, _y, t in texts]))
            loaded = tap(s, sb.CONFIRM_LOAD)
            if loaded != words:
                problems.append(("loaded", n, loaded))
    finally:
        R.draw.text = real_text
    check(not problems, f"{frames} frames: every string drawn is the reference's, in its place: {problems[:3]}")


def test_italian():
    """
    0050: the same screens in Italian, really drawn: the texts are the table's, no English
    one is left, and every text still fits where the English one did
    """
    import os
    from seedsigner.gui import seedmax_l10n
    from seedsigner.gui.seedmax_strings import ITALIAN
    seedmax_l10n.install()
    before = os.environ.get("LANGUAGE")
    os.environ["LANGUAGE"] = "it"
    d = R.draw
    real_text = d.text
    drawn, fitted = [], []

    def spy(xy, text, *args, **kwargs):
        drawn.append(str(text))
        return real_text(xy, text, *args, **kwargs)

    def render(screen, name):
        drawn.clear()
        fitted.clear()
        real_fit = type(screen).fit

        def fit(text, size, width, bold=True, mono=False, minimum=10):
            f = real_fit(screen, text, size, width, bold, mono, minimum)
            fitted.append((text, size, f.size, d.textlength(text, font=f), width))
            return f

        screen.fit = fit
        d.text = spy
        try:
            screen._render()
        finally:
            d.text = real_text
            del screen.fit
        small = [(t, asked, got) for t, asked, got, _w, _room in fitted if got < min(asked, 14) or got < asked - 6]
        check(not small, f"it, {name}: no text shrunk to fit below 14 px or by more than 6: {small}")
        wide = [(t, round(w), room) for t, _a, _g, w, room in fitted if w > room]
        check(not wide, f"it, {name}: every fitted text is inside its space: {wide}")
        title_font = screen.font(screen.title_font_size)
        check(d.textlength(screen.top_nav.text, font=title_font) <= W - 2 * 70, f"it, {name}: title '{screen.top_nav.text}' fits between the arrows")
        english = sorted(t for t in drawn if t in ITALIAN and ITALIAN[t] != t)
        check(not english, f"it, {name}: no English text left: {english}")
        return list(drawn), screen.top_nav.text

    try:
        s = bits_screen(12)
        texts, title = render(s, "bits, first word")
        check(title == "Parola 1 di 12" and {"Cancella", "Avanti", "0 / 11 bit"} <= set(texts), f"it, bits: {title}, {texts}")
        feed(s, SPEC_12_BITS)
        texts, title = render(s, "bits, last word")
        check(title == "Parola 12 di 12" and {"Rivedi", "7 bit tuoi + 4 bit di checksum"} <= set(texts), f"it, last word: {title}, {texts}")
        check(d.textlength("7 bit tuoi + 4 bit di checksum", font=s.font(15, bold=False)) <= W - 2 * PAD, "it: caption of the last word fits")
        s.apply(("back",))
        texts, _title = render(s, "leave, bits")
        check({"Uscire? I bit andranno persi.", "128 bit inseriti finora", "Resta", "Esci"} <= set(texts), f"it, leave bits: {texts}")
        tap(s, sb.LEAVE_STAY)
        tap(s, sb.KEY_NEXT)
        s._render()
        s.after_render()
        texts, title = render(s, "review")
        check(title == "Le tue 12 parole" and {"Checksum OK · fingerprint 39d92ab1", "Carica in sessione", "Fine"} <= set(texts),
              f"it, review: {title}, {texts[-4:]}")
        check([t for t in texts if t in WL] == "clerk frown brain duty marble high that rich keep jeans patch frame".split(), "it, review: the twelve words are the English BIP-39 words, in order")
        tap(s, sb.SIDE_BUTTON)
        texts, _title = render(s, "leave, review")
        check({"Uscire? Le parole non saranno caricate.", "Non le hai ancora scritte? Andranno perse.", "Resta", "Esci"} <= set(texts),
              f"it, leave review: {texts}")
        tap(s, sb.LEAVE_STAY)
        tap(s, sb.MAIN_BUTTON)
        texts, title = render(s, "confirmation")
        check(title == "Carica seed" and {"Caricare questo seed nella sessione?", "12 parole · 39d92ab1", "In memoria fino allo spegnimento.",
                                          "Poi: Finalizza Seed (passphrase facoltativa).", "Annulla", "Carica"} <= set(texts),
              f"it, confirmation: {title}, {texts}")
        s = bits_screen(24)
        feed(s, "01" * 128)
        tap(s, sb.KEY_NEXT)
        texts, title = render(s, "review of 24 words, page 1")
        check(title == "24 parole · 1 di 2" and {"Parole 1-12 di 24", "Avanti: parole 13-24"} <= set(texts), f"it, 24 words: {title}, {texts[-3:]}")
        s = bits_screen(12)
        feed(s, "0" * 128)
        tap(s, sb.KEY_NEXT)
        texts, _title = render(s, "weak entropy")
        check("Entropia debole: tutti i bit uguali" in texts, f"it, weak entropy: {texts[-3:]}")

        wl = sb.SeedMaxWordListScreen(wordlist=WL)
        texts, title = render(wl, "word list")
        check(title == "Lista parole BIP-39" and "Canc" in texts and "1-3 di 2048" in texts, f"it, word list: {title}, {[t for t in texts if ' di ' in t]}")
        check([t for t in texts if t in WL][:3] == WL[:3], "it, word list: the words are the English BIP-39 words")

        g = sb.SeedMaxGuideScreen(pages=vb.GUIDE_PAGES)
        f = g.font(sb.GUIDE_FONT, bold=False)
        for page, data in enumerate(vb.GUIDE_PAGES):
            n = page + 1
            g.page = page
            texts, title = render(g, f"instructions {n}")
            check(title == f"Istruzioni {n}/7", f"it, instructions {n}: title {title}")
            check(g.page_bottom(page) <= sb.GUIDE_BOTTOM, f"it, instructions {n}: content ends at {g.page_bottom(page)} (limit {sb.GUIDE_BOTTOM})")
            check(ITALIAN[data["title"]] in texts, f"it, instructions {n}: heading {ITALIAN[data['title']]}")
            for kind, _y, content in g.layout(page):
                if kind in ("lead", "point"):
                    room = W - 2 * PAD if kind == "lead" else W - PAD - sb.GUIDE_TEXT_X
                    check(max(d.textlength(line, font=f) for line in content) <= room, f"it, instructions {n}: {kind} inside the screen")
                elif kind == "rules":
                    for label, value in content:
                        label, shown = ITALIAN[label], (value if value in ("0", "1") else ITALIAN[value])
                        if value in ("0", "1"):
                            right = d.textlength(value, font=g.font(19, mono=True)) + 20 + d.textlength("bit", font=g.font(12, bold=False))
                        else:
                            right = d.textlength(shown, font=g.font(14, bold=False))
                        check(d.textlength(label, font=g.font(15)) + right + 12 + 14 + 16 <= W - 2 * PAD,
                              f"it, instructions {n}: rule '{label}' and its bit don't touch")
            points = [" ".join(c) for k, _y, c in g.layout(page) if k == "point"]
            check(points == [" ".join(ITALIAN[t].split()) for t in data.get("points", ())], f"it, instructions {n}: points, no word lost")
            strip = count((0, sb.GUIDE_BOTTOM + 1, 479, sb.GUIDE_PREV[1] - 2), GUIConstants.BODY_FONT_COLOR)
            check(strip == 0, f"it, instructions {n}: clear above the buttons")
            room = W - 2 * PAD
            if data.get("badge"):
                room -= d.textlength(ITALIAN[data["badge"][0]].upper(), font=g.font(11)) + 16 + 8
            check(g.fit(ITALIAN[data["title"]], 19, room).size >= 16, f"it, instructions {n}: heading fits next to its badge")
        check({"Indietro", "Fine"} <= set(texts), f"it, instructions: Previous and Done on the last page: {texts[-2:]}")
    finally:
        d.text = real_text
        if before is None:
            os.environ.pop("LANGUAGE", None)
        else:
            os.environ["LANGUAGE"] = before


screen = test_bits()
test_review(screen)
test_drawn_text()
test_word_list()
test_guide()
test_italian()

print(f"\n{len(failures)} failure(s)")
sys.exit(1 if failures else 0)
