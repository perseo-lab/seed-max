"""
Seed Max (0046): Settings > Brightness, for the session only. The frame is dimmed on its
way to the panel; at 100 % (and for QR codes) it goes out byte for byte as before.
"""
import sys
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from base import BaseTest, FlowTest, FlowStep

from seedsigner.hardware.displays import seedmax_brightness as B


@pytest.fixture(autouse=True)
def _reset_brightness():
    B.reset()
    yield
    B.reset()


def frame():
    img = Image.new("RGB", (480, 320), (10, 14, 48))
    img.putpixel((0, 0), (255, 255, 255))
    img.putpixel((1, 0), (69, 230, 214))
    img.putpixel((2, 0), (0, 0, 0))
    img.putpixel((3, 0), (255, 159, 10))
    return img


def test_boot_level_is_100_and_untouched():
    assert B.level() == 100 and not B.is_dimmed()
    img = frame()
    assert B.apply(img) is img, "at 100 % the very same frame goes out"


def test_levels_and_refusals():
    assert B.LEVELS == (100, 85, 70, 55), "no 40 % (review P4)"
    for p in B.LEVELS:
        assert B.set_level(p) == p and B.level() == p
    for bad in (0, 10, 39, 40, 54, 101, 50, True, "70", None, 70.0 + 0.5):
        with pytest.raises(ValueError):
            B.set_level(bad)
    assert B.level() == 55, "a refused value leaves the level as it was"


def test_dimming_scales_every_channel_and_never_touches_the_canvas():
    img = frame()
    before = img.tobytes()
    for p in (85, 70, 55):
        B.set_level(p)
        out = B.apply(img)
        assert out is not img and img.tobytes() == before
        assert out.getpixel((0, 0)) == tuple([(255 * p + 50) // 100] * 3)
        assert out.getpixel((2, 0)) == (0, 0, 0)
        r, g, b = out.getpixel((3, 0))
        assert (r, g, b) == ((255 * p + 50) // 100, (159 * p + 50) // 100, (10 * p + 50) // 100)
    B.set_level(55)
    assert max(B.apply(img).getpixel((0, 0))) == 140, "55 %: white becomes 140/255"


def test_full_brightness_hold_nests():
    B.set_level(55)
    img = frame()
    with B.full_brightness():
        assert B.apply(img) is img and not B.is_dimmed()
        with B.full_brightness():
            assert B.apply(img) is img
        assert B.apply(img) is img, "still held by the outer QR"
    assert B.apply(img) is not img and B.is_dimmed()


def test_full_brightness_released_on_exception():
    B.set_level(70)
    with pytest.raises(RuntimeError):
        with B.full_brightness():
            raise RuntimeError("screen failed")
    assert B.is_dimmed()


def test_non_rgb_frames():
    B.set_level(70)
    out = B.apply(Image.new("RGBA", (4, 4), (200, 100, 50, 255)))
    assert out.mode == "RGB" and out.getpixel((0, 0)) == (140, 70, 35)


def _driver():
    for name in ("RPi", "RPi.GPIO", "spidev"):
        sys.modules.setdefault(name, MagicMock())
    from seedsigner.hardware.displays import ili9486
    drv = ili9486.ILI9486.__new__(ili9486.ILI9486)
    drv._width, drv._height = 480, 320
    sent = []
    drv._write_region = lambda x0, y0, w, h, px: sent.append((x0, y0, w, h, px))
    return drv, sent, ili9486


def test_driver_bytes_identical_at_100_and_dimmed_below():
    drv, sent, ili9486 = _driver()
    img = frame()
    drv.show_image(img)
    assert sent[-1][4] == ili9486.image_to_rgb565_be(img), "100 %: same bytes as v5.12"
    B.set_level(55)
    drv.show_image(img)
    assert sent[-1][4] == ili9486.image_to_rgb565_be(B.apply(img)) != ili9486.image_to_rgb565_be(img)
    with B.full_brightness():
        drv.show_image(img)
    assert sent[-1][4] == ili9486.image_to_rgb565_be(img), "a QR goes out at 100 %"


def test_driver_rows_dimmed_like_the_frame():
    drv, sent, ili9486 = _driver()
    img = frame()
    B.set_level(55)
    drv.show_rows(img, 0, 9)
    x0, y0, w, h, px = sent[-1]
    assert (y0, h) == (0, 10)
    whole = ili9486.image_to_rgb565_be(B.apply(img))
    assert px == whole[:480 * 2 * 10], "the hold-to-confirm bar dims like the rest of the screen"


def test_qr_display_screen_holds_full_brightness():
    from seedsigner.gui.screens.screen import QRDisplayScreen, BaseScreen
    B.set_level(55)
    seen = []

    def base_display(self):
        seen.append(B.is_dimmed())
        return 0

    s = QRDisplayScreen.__new__(QRDisplayScreen)
    for touch in (True, False):
        s.touch_controls = touch
        with patch.object(BaseScreen, "display", base_display), \
                patch("seedsigner.hardware.power.BatteryMonitor.get_instance", return_value=MagicMock()):
            assert s.display() == 0
    assert seen == [False, False], "full brightness while the QR is up"
    assert B.is_dimmed(), "dimmed again once the QR is closed"


class TestBrightnessView(BaseTest):

    def run_view(self, ret, **view_args):
        from seedsigner.views.settings_views import SeedMaxBrightnessView
        captured = {}
        view = SeedMaxBrightnessView(**view_args)

        def run_screen(cls, **kw):
            captured.update(kw)
            return ret
        view.run_screen = run_screen
        return view.run(), captured

    def test_shows_levels_with_current_checked(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        B.set_level(70)
        dest, kw = self.run_view(RET_CODE__BACK_BUTTON)
        assert [b.button_label for b in kw["button_data"]] == ["100 %", "85 %", "70 %", "55 %"]
        assert kw["checked_buttons"] == [2] and kw["selected_button"] == 2

    def test_choice_applies_and_stays(self):
        from seedsigner.views.settings_views import SeedMaxBrightnessView
        dest, _kw = self.run_view(3, parent_initial_scroll=7)
        assert B.level() == 55
        assert dest.View_cls is SeedMaxBrightnessView and dest.skip_current_view
        assert dest.view_args == {"parent_initial_scroll": 7, "selected_button": 3}
        dest, _kw = self.run_view(0)
        assert B.level() == 100 and not B.is_dimmed()

    def test_back_lands_on_brightness_in_settings(self):
        from seedsigner.gui.screens.screen import RET_CODE__BACK_BUTTON
        from seedsigner.views.settings_views import SettingsMenuView
        dest, _kw = self.run_view(RET_CODE__BACK_BUTTON, parent_initial_scroll=3)
        assert dest.View_cls is SettingsMenuView
        assert dest.view_args == {"selected_attr": "seedmax_brightness", "initial_scroll": 3}
        assert B.level() == 100, "Back changes nothing"

    def test_out_of_range_answers_change_nothing(self):
        from seedsigner.views.settings_views import SettingsMenuView
        B.set_level(85)
        for ret in (4, 5, -3, True, False, "x", None):
            dest, _kw = self.run_view(ret)
            assert dest.View_cls is SettingsMenuView and B.level() == 85

    def test_settings_menu_selects_brightness_coming_back(self):
        from seedsigner.hardware import hw_profile
        from seedsigner.views.settings_views import SettingsMenuView
        captured = {}
        view = SettingsMenuView(selected_attr="seedmax_brightness")
        view.run_screen = lambda cls, **kw: (captured.update(kw), -1)[1]
        view.screen = MagicMock()
        with patch.object(hw_profile, "has_battery_gauge", lambda: True):
            view.run()
        labels = [b.button_label for b in captured["button_data"]]
        assert labels[captured["selected_button"]] == "Brightness"
        assert "Touch calibration" not in labels
