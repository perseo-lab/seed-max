"""
Seed Max (v6): Settings > Version on the Max. Its own version and the SeedSigner release it
is a fork of; the build's commit and time when the image has them; and the screen still
opens when SeedSigner's Version cannot read version.json (it raises in that case).
"""
from datetime import datetime
from unittest.mock import patch

from base import BaseTest

from seedsigner.gui import seedmax
from seedsigner.gui.screens import settings_screens
from seedsigner.helpers.version import Version
from seedsigner.views import settings_views
from seedsigner.views.view import View


class TestSeedMaxVersion(BaseTest):
    def run_version(self):
        seen = {}
        with patch.object(View, "run_screen", lambda view, cls, **kw: (seen.update(kw, cls=cls), 0)[1]):
            dest = settings_views.VersionView().run()
        return dest, seen

    def test_names_the_max_and_its_base(self):
        assert seedmax.SEEDMAX_VERSION == "6.0" and seedmax.BASE_VERSION == "0.8.8"
        when = datetime(2026, 12, 11, 12, 0, 0)
        with patch.object(Version, "get_short_commit_hash", lambda: "1a2b3c4"), \
                patch.object(Version, "get_version_timestamp", lambda: when):
            dest, seen = self.run_version()
        assert seen["cls"] is settings_screens.VersionScreen
        assert seen["version_name"] == "Seed Max 6.0" and seen["version_fork"] == "SeedSigner 0.8.8"
        assert seen["short_commit_hash"] == "1a2b3c4" and seen["version_timestamp"] == when
        # back to Settings, on Version
        assert dest.View_cls is settings_views.SettingsMenuView
        assert dest.view_args == {"selected_button_option": settings_views.SettingsMenuView.VERSION}

    def test_opens_without_version_json(self):
        def broken():
            raise Exception("Could not read the version timestamp from the version.json file.")
        with patch.object(Version, "get_short_commit_hash", broken), patch.object(Version, "get_version_timestamp", broken):
            dest, seen = self.run_version()
        assert seen["version_name"] == "Seed Max 6.0" and seen["version_fork"] == "SeedSigner 0.8.8"
        assert seen["short_commit_hash"] is None and seen["version_timestamp"] is None
        assert dest.View_cls is settings_views.SettingsMenuView

    def test_settings_come_back_on_version(self):
        seen = {}
        with patch.object(View, "run_screen", lambda view, cls, **kw: (seen.update(kw), -1)[1]):
            view = settings_views.SettingsMenuView(selected_button_option=settings_views.SettingsMenuView.VERSION)
            from unittest.mock import MagicMock
            view.screen = MagicMock()
            view.run()
        labels = [b.button_label for b in seen["button_data"]]
        assert labels[-1] == "Version" and seen["selected_button"] == len(labels) - 1


SPLASH = r'''
import sys
sys.path.insert(0, sys.argv[1])
sys.argv = [sys.argv[0]]
import seedsigner_max_harness as h
from unittest.mock import patch
from seedsigner.gui.renderer import Renderer
from seedsigner.hardware import hw_profile
from seedsigner.views.screensaver import OpeningSplashView
from seedsigner.views.view import View
h.TestRenderer.configure_instance()
assert hw_profile.is_max_profile()
tried = []
def fail(view, cls, **kw):
    tried.append(cls.__name__)
    raise Exception(f"{cls.__name__} failed")
with patch.object(View, "run_screen", fail):
    OpeningSplashView().run()
print("BOOT GOES ON", tried)
'''


def test_boot_goes_on_when_both_splashes_fail():
    """
    Independent review of v6: if the Max's splash fails, SeedSigner's is the fallback, and
    SeedSigner 0.8.8's splash reads version.json (it raises without it). The boot must go
    on: OpeningSplashView.run() is outside the Controller's try. Real modules, in a separate
    interpreter (the regular suite replaces the screensaver module with a mock).
    """
    import os, subprocess, sys
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = dict(os.environ, PYTHONPATH=os.path.join(root, "src"))
    r = subprocess.run([sys.executable, "-c", SPLASH, os.path.join(root, "tests")],
                       capture_output=True, text=True, env=env, timeout=300)
    assert r.returncode == 0, r.stderr[-2000:]
    assert "BOOT GOES ON ['SeedMaxSplashScreen', 'OpeningSplashScreen']" in r.stdout, r.stdout[-1000:]
