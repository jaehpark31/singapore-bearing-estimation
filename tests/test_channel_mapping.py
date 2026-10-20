"""Independent channel ranking must preserve permutations, gaps and review flags."""

import unittest
import numpy as np
from bearing_estimation.evaluation.channel_mapping import channel_power_evidence, summarize_mapping


class ChannelMappingTests(unittest.TestCase):
    def test_observed_winner_is_independent_of_physical_target_or_channel_number(self):
        rate = 8000
        rng = np.random.default_rng(512)
        source = rng.normal(size=2 * rate)
        gains = np.array([0.01, 0.02, 0.16, 0.04])
        audio = source[:, None] * gains
        summary, frames, levels = channel_power_evidence(audio, rate, (0.4, 1.6))
        self.assertEqual(summary["dominant_usb_channel_one_based"], 3)
        self.assertEqual(summary["runner_up_usb_channel_one_based"], 4)
        self.assertAlmostEqual(summary["top_two_margin_db"], 20 * np.log10(4))
        self.assertEqual(summary["selected_winner_fraction"], 1)
        self.assertAlmostEqual(frames[0]["frame_center_s"], 0.42)
        self.assertEqual(int(np.argmax(levels)) + 1, 3)
        permutation = [2, 0, 3, 1]
        moved, _, _ = channel_power_evidence(audio[:, permutation], rate, (0.4, 1.6))
        self.assertEqual(moved["dominant_usb_channel_one_based"], 1)

    def test_missing_targets_and_conflicting_winners_are_not_filled_or_reassigned(self):
        rows = [
            dict(physical_mic_label=1, dominant_usb_channel_one_based=2, review_flags=[]),
            dict(physical_mic_label=3, dominant_usb_channel_one_based=2, review_flags=[]),
        ]
        summary = summarize_mapping(rows, range(1, 4))
        self.assertEqual(summary["missing_physical_mic_labels"], [2])
        self.assertEqual(summary["conflicting_usb_channels_one_based"], [2])
        self.assertFalse(summary["one_to_one_complete"])
        self.assertFalse(summary["mapping_confirmed"])

    def test_complete_permutation_still_requires_explicit_review(self):
        rows = [
            dict(physical_mic_label=1, dominant_usb_channel_one_based=2, review_flags=[]),
            dict(
                physical_mic_label=2,
                dominant_usb_channel_one_based=1,
                review_flags=["partial_reference_requires_review"],
            ),
        ]
        summary = summarize_mapping(rows, range(1, 3))
        self.assertTrue(summary["one_to_one_complete"])
        self.assertEqual(summary["positions_with_review_flags"], [2])
        self.assertFalse(summary["mapping_confirmed"])
        with self.assertRaisesRegex(ValueError, "distinct"):
            summarize_mapping(rows + [rows[0]], range(1, 3))

    def test_invalid_or_short_intervals_cannot_produce_mapping_evidence(self):
        audio = np.zeros((8000, 2))
        for interval in ((-1, 0.5), (0, 2), (0.5, 0.51)):
            with self.subTest(interval=interval), self.assertRaises(ValueError):
                channel_power_evidence(audio, 8000, interval)


if __name__ == "__main__":
    unittest.main()
