from unittest.mock import patch

# Must import test base before the Controller
from base import FlowTest, FlowStep

from seedsigner.gui.screens.screen import RET_CODE__POWER_BUTTON
from seedsigner.hardware.camera import CameraConnectionError
from seedsigner.models.settings import Settings
from seedsigner.views.scan_views import ScanView
from seedsigner.views.tools_views import ToolsCalcFinalWordNumWordsView, ToolsMenuView
from seedsigner.views.view import CameraConnectionErrorView, MainMenuView, NotYetImplementedView, PowerOptionsView, PowerOffView, RestartView, UnhandledExceptionView, View




# Seed Max (0037): on the Max, Home > Tools opens the Max's own Tools menu (same entries)
from seedsigner.hardware import hw_profile as _hw
from seedsigner.views.seedmax_tools import SeedMaxToolsMenuView as _MaxTools
TOOLS_MENU = _MaxTools if _hw.is_max_profile() else ToolsMenuView
# Seed Max (0049): the Max's Tools has no "Calc 12th/24th word" (it is in Load a seed);
# the arbitrary View that raises is Tools > Seed builder there
if _hw.is_max_profile():
    from seedsigner.views.seedmax_builder import SeedMaxBuilderMenuView as _Builder
    TOOLS_TO_A_VIEW_THAT_RAISES = [FlowStep(TOOLS_MENU, button_data_selection=TOOLS_MENU.BUILDER),
                                   FlowStep(_Builder, screen_return_value=Exception("Test exception"))]
else:
    TOOLS_TO_A_VIEW_THAT_RAISES = [FlowStep(TOOLS_MENU, button_data_selection=TOOLS_MENU.KEYBOARD),
                                   FlowStep(ToolsCalcFinalWordNumWordsView, screen_return_value=Exception("Test exception"))]

class TestViewFlows(FlowTest):

    def test_restart_flow(self):
        """
        Basic flow from MainMenuView to RestartView
        """
        with patch('seedsigner.views.view.RestartView.DoResetThread'):
            self.run_sequence([
                FlowStep(MainMenuView, screen_return_value=RET_CODE__POWER_BUTTON),
                FlowStep(PowerOptionsView, button_data_selection=PowerOptionsView.RESET),
                FlowStep(RestartView),
            ])


    def test_power_off_flow(self):
        """
        Basic flow from MainMenuView to PowerOffView
        """
        self.run_sequence([
            FlowStep(MainMenuView, screen_return_value=RET_CODE__POWER_BUTTON),
            FlowStep(PowerOptionsView, button_data_selection=PowerOptionsView.POWER_OFF),
            FlowStep(PowerOffView),  # returns BackStackView
            FlowStep(PowerOptionsView),
        ])


    def test_not_yet_implemented_flow(self):
        """
        Run an incomplete View that returns None and ensure that we get the NotYetImplementedView
        """
        class IncompleteView(View):
            def run(self):
                self.run_screen(None)
                return None

        self.run_sequence([
            FlowStep(IncompleteView),
            FlowStep(NotYetImplementedView),
            FlowStep(MainMenuView),
        ])


    def test_unhandled_exception_flow(self):
        """
        Basic flow from any arbitrary View to the UnhandledExceptionView
        """
        self.run_sequence([
            FlowStep(MainMenuView, button_data_selection=MainMenuView.TOOLS),
            *TOOLS_TO_A_VIEW_THAT_RAISES,  # <-- force an exception
            FlowStep(UnhandledExceptionView),
            FlowStep(MainMenuView),
        ])


    def test__camera_connection_error__flow(self):
        """
        Simulate a camera connection error and ensure that we get the
        CameraConnectionErrorView.
        """
        # Force a camera exception during `ScanView.run()`
        with patch('seedsigner.views.scan_views.ScanView.run') as mock_run:
            mock_run.side_effect = CameraConnectionError()

            self.run_sequence([
                FlowStep(MainMenuView, button_data_selection=MainMenuView.SCAN),
                FlowStep(ScanView),
                FlowStep(UnhandledExceptionView, is_redirect=True),
                FlowStep(CameraConnectionErrorView),
                FlowStep(MainMenuView),
            ])