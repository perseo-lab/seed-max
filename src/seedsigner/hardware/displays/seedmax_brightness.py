"""
Seed Max (0046): display brightness for this session.

The Waveshare 3.5" RPi LCD (A) has no software backlight control (its LEDs sit on the
fixed 3.3 V rail), so the frame itself is dimmed: every colour channel is scaled to the
chosen level just before the frame goes to the panel (ILI9486 driver). The canvas the
screens draw on is never changed; at 100 % the frame is sent untouched, byte for byte
as before. Black stays as black as the panel allows and the backlight draws the same
current: this is for comfort, not to save the battery.

* Levels 100 / 85 / 70 / 55 %. No 40 %: the independent review (P4)
  estimated that at 40 % the red and orange warnings of the transaction review lose too
  much contrast against the night-blue background (ERROR about 1.5:1). So 55 % is the lowest level.
* Only in RAM: every boot starts at 100 %; nothing is written anywhere.
* QR codes are always sent at 100 % (QRDisplayScreen holds `full_brightness()` while it
  is up), so Sparrow or a phone can read them as before; they keep their own
  brightness control.
"""
from contextlib import contextmanager
from threading import Lock

LEVELS = (100, 85, 70, 55)

_lock = Lock()
_level = 100
_full = 0           # > 0 while a screen asks for full brightness (a QR code)
_luts = {}


def level() -> int:
    return _level


def set_level(percent: int) -> int:
    """ Set one of LEVELS (anything else is refused); returns the level in force """
    global _level
    if isinstance(percent, bool) or percent not in LEVELS:
        raise ValueError(f"brightness must be one of {LEVELS}")
    with _lock:
        _level = percent
    return _level


def reset():
    """ Back to 100 % and no QR hold (tests) """
    global _level, _full
    with _lock:
        _level, _full = 100, 0


def is_dimmed() -> bool:
    return _level < 100 and _full == 0


@contextmanager
def full_brightness():
    """ While inside, frames go out at 100 % whatever the level """
    global _full
    with _lock:
        _full += 1
    try:
        yield
    finally:
        with _lock:
            _full = max(0, _full - 1)


def _lut(percent: int) -> list:
    table = _luts.get(percent)
    if table is None:
        channel = [(v * percent + 50) // 100 for v in range(256)]
        table = _luts[percent] = channel * 3
    return table


def apply(image):
    """
    The frame to send: `image` itself at 100 % (or under full_brightness()), otherwise
    a dimmed RGB copy. Never modifies `image`.
    """
    with _lock:
        percent = 100 if _full else _level
    if percent >= 100:
        return image
    if image.mode != "RGB":
        image = image.convert("RGB")
    return image.point(_lut(percent))
