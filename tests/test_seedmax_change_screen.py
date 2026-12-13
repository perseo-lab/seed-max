"""
Seed Max (v6): SeedSigner 0.8.8's change screen with the Max's whole grouped address.
Regression (independent review of v6): a VERIFIED change whose index is far beyond the
inputs' has two status lines, and the spacing code unpacked the grouped address's 3-item
text_params as FormattedAddress's 4-item ones: ValueError, the transaction could not be
reviewed nor signed. Drawn on the real 480x320 renderer in a separate interpreter, like
the other Max screen checks.
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SCRIPT = r'''
import sys
sys.path.insert(0, sys.argv[1])
sys.argv = [sys.argv[0]]
import seedsigner_max_harness as h
from seedsigner.gui.renderer import Renderer
from seedsigner.gui.screens.psbt_screens import PSBTChangeDetailsScreen
from seedsigner.gui.screens.screen import ButtonOption
from seedsigner.gui.components import SeedMaxGroupedAddress
h.TestRenderer.configure_instance()
ADDR = {
    "single": "bc1q6ghg3vqmr6aeqzqlndzm87y7gc5x3z4ahl6upc",
    "multisig": "bc1qea2gpw8sx3j6znkdkwgqyax2ytfxtyyfjxuzql3w6w9pz3wmzs9qtmkkll",
}
out = []
for name, addr in ADDR.items():
    for render_as, distant in ((PSBTChangeDetailsScreen.RENDER_CHANGE_AS__VERIFIED, True),
                               (PSBTChangeDetailsScreen.RENDER_CHANGE_AS__VERIFIED, False),
                               (0, True)):
        screen = PSBTChangeDetailsScreen(
            title="Your Change", button_data=[ButtonOption("Next")], amount=12345, address=addr,
            is_multisig=(name == "multisig"), render_change_as=render_as,
            is_address_index_beyond_window=distant, derivation_path_addr_index=20345,
            fingerprint="73c5da0a", derivation_path="m/84h/0h/0h/1/20345")
        screen._render()
        grouped = [c for c in screen.components if isinstance(c, SeedMaxGroupedAddress)]
        out.append(f"{name} {render_as} {distant} ok grouped={len(grouped)}")
print("\n".join(out))
'''


def test_change_screen_two_status_lines():
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    r = subprocess.run([sys.executable, "-c", SCRIPT, os.path.join(ROOT, "tests")],
                       capture_output=True, text=True, env=env, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    lines = [l for l in r.stdout.splitlines() if " ok grouped=" in l]
    assert len(lines) == 6, r.stdout[-2000:]
    assert all(l.endswith("grouped=1") for l in lines), lines


KEYBOARDS = r'''
import sys
sys.path.insert(0, sys.argv[1])
sys.argv = [sys.argv[0]]
import seedsigner_max_harness as h
from seedsigner.gui.screens.seed_screens import SeedAddPassphraseScreen
h.TestRenderer.configure_instance()
screen = SeedAddPassphraseScreen(title="Passphrase")
for name in ("keyboard_abc", "keyboard_ABC", "keyboard_digits", "keyboard_symbols_1", "keyboard_symbols_2"):
    kb = getattr(screen, name)
    right = kb.rect[2]
    worst = max(k.screen_x + kb.key_width * k.size + (k.size - 1) * kb.x_gap for row in kb.keys for k in row)
    print(f"{name} right={right} keys_end={worst}")
'''


def test_passphrase_keyboards_fit():
    """
    Independent review of v6: SeedSigner 0.8.8 made the letters' DEL key 3 cells wide; on the
    Max's 9-column passphrase keyboards it ran past the keyboard into the right panel and left
    a dead ghost key on the other keyboards. Every key must end inside the keyboard.
    """
    env = dict(os.environ, PYTHONPATH=os.path.join(ROOT, "src"))
    r = subprocess.run([sys.executable, "-c", KEYBOARDS, os.path.join(ROOT, "tests")],
                       capture_output=True, text=True, env=env, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    rows = [l.split() for l in r.stdout.splitlines() if " keys_end=" in l]
    assert len(rows) == 5, r.stdout[-2000:]
    for name, right, end in rows:
        assert int(end.split("=")[1]) <= int(right.split("=")[1]), (name, right, end)
