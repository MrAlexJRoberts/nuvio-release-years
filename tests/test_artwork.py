import unittest

from release_years.artwork import CANVAS_SIZE, render_wordmark

LABELS = [f"{decade}s" for decade in range(1960, 2100, 10)] + [str(year) for year in range(2020, 2040)]


class WordmarkTest(unittest.TestCase):
    def test_is_white_on_a_fully_transparent_canvas(self):
        image = render_wordmark("1960s")
        self.assertEqual((image.mode, image.size), ("RGBA", CANVAS_SIZE))
        red, green, blue, alpha = image.split()
        self.assertEqual([channel.getextrema() for channel in (red, green, blue)], [(255, 255)] * 3)
        self.assertEqual(alpha.getextrema(), (0, 255))
        corners = [(0, 0), (CANVAS_SIZE[0] - 1, 0), (0, CANVAS_SIZE[1] - 1), (CANVAS_SIZE[0] - 1, CANVAS_SIZE[1] - 1)]
        self.assertEqual([alpha.getpixel(corner) for corner in corners], [0] * 4)

    def test_fits_centred_at_one_height(self):
        heights = set()
        for label in LABELS:
            left, top, right, bottom = render_wordmark(label).getchannel("A").getbbox()
            self.assertLessEqual(right - left, CANVAS_SIZE[0] * 0.9, label)
            self.assertLessEqual(abs(left + right - CANVAS_SIZE[0]), 2, label)
            self.assertLessEqual(abs(top + bottom - CANVAS_SIZE[1]), 2, label)
            heights.add(bottom - top)
        self.assertLessEqual(max(heights) - min(heights), 6)

    def test_labels_differ(self):
        self.assertEqual(len({render_wordmark(label).tobytes() for label in LABELS}), len(LABELS))


if __name__ == "__main__":
    unittest.main()
