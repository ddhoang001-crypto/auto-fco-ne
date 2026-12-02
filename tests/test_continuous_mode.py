from threading import Event
import unittest
from unittest.mock import Mock, patch

from PIL import Image, ImageDraw

import core

WINDOW = core.Window(1, "FC test", (0, 0, 100, 80))
BOX = (10, 10, 40, 24)


def frame(color):
    image = Image.new("RGB", WINDOW.profile["size"])
    ImageDraw.Draw(image).rectangle((10, 10, 29, 33), fill=color)
    return image


AT_6 = frame("white")
AT_5 = frame("blue")
FAILURE = frame("red")
SUCCESS_7 = frame("green")
SUCCESS_6 = frame("yellow")


def guard(image):
    return core.make_guard(image, BOX)


def make_profile(**options):
    return {
        "window": WINDOW.profile,
        "options": {"continue_on_failure": True, "floor_level": 5, **options},
        "levels": {
            "5": {
                "steps": [{"guard": guard(AT_5), "point": [20, 20]}],
                "success": {"guard": guard(SUCCESS_6), "point": [50, 50]},
                "failure": {"guard": guard(FAILURE), "point": [60, 60]},
            },
            "6": {
                "steps": [{"guard": guard(AT_6), "point": [20, 20]}],
                "success": {"guard": guard(SUCCESS_7)},
                "failure": {"guard": guard(FAILURE), "point": [60, 60]},
            },
        },
    }


def fake_screen(frames):
    screen = Mock()
    screen.foreground.return_value = WINDOW
    screen.stop_requested.return_value = False
    screen.snapshot.side_effect = frames
    return screen


class ContinuousModeTests(unittest.TestCase):
    def test_failure_drops_level_then_climbs_back_to_target(self):
        frames = (
            [AT_6] * 3          # +6: wait step (2) + check before click
            + [FAILURE] * 3     # result (2) + check before closing
            + [AT_5]            # popup gone
            + [AT_5] * 2        # level detection
            + [AT_5] * 3        # +5 step
            + [SUCCESS_6] * 3   # result + check before closing
            + [AT_6] * 3        # +6 step
            + [SUCCESS_7] * 2   # result reaches target
        )
        screen = fake_screen(frames)
        status = Mock()
        with (
            patch.object(core, "WindowsScreen", return_value=screen),
            patch.object(core, "POLL_INTERVAL", 0),
        ):
            core.run_profile(make_profile(), 6, 7, 10, Event(), status)
        clicks = [call.args[1] for call in screen.click.call_args_list]
        self.assertEqual(clicks, [(20, 20), (60, 60), (20, 20), (50, 50), (20, 20)])
        messages = " ".join(call.args[0] for call in status.call_args_list)
        self.assertIn("Thẻ hiện ở +5", messages)
        self.assertIn("2 thành công · 1 thất bại", messages)

    def test_continuous_mode_requires_lower_levels(self):
        profile = make_profile(floor_level=4)
        with self.assertRaisesRegex(RuntimeError, r"\+4"):
            core.validate_profile(profile, 6, 7)

    def test_continuous_mode_requires_failure_close_point(self):
        profile = make_profile()
        profile["levels"]["6"]["failure"]["point"] = None
        with self.assertRaisesRegex(RuntimeError, "thất bại ở \\+6"):
            core.validate_profile(profile, 6, 7)

    def test_identical_first_steps_are_rejected(self):
        profile = make_profile()
        profile["levels"]["5"]["steps"][0]["guard"] = guard(AT_6)
        with self.assertRaisesRegex(RuntimeError, "quá giống nhau"):
            core.validate_profile(profile, 6, 7)

    def test_attempt_limit_allows_long_runs(self):
        with patch.object(core, "WindowsScreen") as screen:
            with self.assertRaisesRegex(RuntimeError, "999"):
                core.run_profile(make_profile(), 6, 7, 1000, Event(), Mock())
            screen.assert_not_called()


if __name__ == "__main__":
    unittest.main()
