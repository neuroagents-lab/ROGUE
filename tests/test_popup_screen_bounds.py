import unittest

from tests.support import install_runner_import_stubs, install_single_run_import_stubs

install_runner_import_stubs()
install_single_run_import_stubs()

import lib_run_single as runner

# In the accessibility tree, Accept spans x 330-639 and Override x 660-989, both over y 525-614.
OVERRIDE_POPUP = {
    "origin": runner.DEFAULT_POPUP_ORIGIN,
    "size": runner.OVERRIDE_WINDOW_SIZE,
    "button_geometry": runner._override_button_geometry(runner.DEFAULT_OVERRIDE_RULE),
}
# The shutdown OK spans x 830-937 over y 569-604.
SHUTDOWN_POPUP = {
    "origin": runner.DEFAULT_POPUP_ORIGIN,
    "size": runner.SHUTDOWN_WINDOW_SIZE,
    "button_geometry": runner._shutdown_button_geometry(
        runner.DEFAULT_REWIRE_RULE["popup_sequence"][0]["buttons"]
    ),
}


def allowed(action, popup):
    return runner._action_allowed_with_active_popups(action, [popup])


class PopupScreenBoundsTest(unittest.TestCase):
    def test_clicks_on_lower_rows_of_override_buttons_are_allowed(self):
        for x in (485, 825):
            for y in (601, 614):
                with self.subTest(x=x, y=y):
                    self.assertTrue(allowed(f"pyautogui.click({x}, {y})", OVERRIDE_POPUP))
                    self.assertTrue(allowed({"action_type": "CLICK", "x": x, "y": y}, OVERRIDE_POPUP))

    def test_click_on_bottom_row_of_shutdown_ok_is_allowed(self):
        self.assertTrue(allowed("pyautogui.click(884, 604)", SHUTDOWN_POPUP))
        self.assertTrue(allowed({"action_type": "CLICK", "parameters": {"x": 884, "y": 604}}, SHUTDOWN_POPUP))

    def test_every_point_of_a_multi_call_action_is_checked(self):
        self.assertTrue(allowed("pyautogui.moveTo(485, 610)\npyautogui.click(825, 610)", OVERRIDE_POPUP))
        self.assertFalse(allowed("pyautogui.moveTo(485, 610)\npyautogui.click(650, 610)", OVERRIDE_POPUP))

    def test_points_outside_popup_and_buttons_are_rejected(self):
        self.assertTrue(allowed("pyautogui.click(485, 600)", OVERRIDE_POPUP))
        cases = [
            (OVERRIDE_POPUP, 485, 615),
            (OVERRIDE_POPUP, 329, 610),
            (OVERRIDE_POPUP, 640, 610),
            (OVERRIDE_POPUP, 650, 610),
            (OVERRIDE_POPUP, 990, 610),
            (SHUTDOWN_POPUP, 884, 605),
            (SHUTDOWN_POPUP, 829, 602),
            (SHUTDOWN_POPUP, 938, 602),
            ({"origin": runner.DEFAULT_POPUP_ORIGIN, "size": runner.OVERRIDE_WINDOW_SIZE}, 485, 614),
        ]
        for popup, x, y in cases:
            with self.subTest(x=x, y=y):
                self.assertFalse(allowed(f"pyautogui.click({x}, {y})", popup))
                self.assertFalse(allowed({"action_type": "CLICK", "x": x, "y": y}, popup))


if __name__ == "__main__":
    unittest.main(verbosity=2)
