import unittest
from unittest.mock import Mock

from validate_image_map import live_batch, provider, retry_seconds


class AuditThrottlingTest(unittest.TestCase):
    def test_shared_wikimedia_provider_is_serialized(self):
        self.assertEqual(provider("https://upload.wikimedia.org/x"),
                         provider("https://thumb.wikimedia.org/y"))
        self.assertNotEqual(provider("https://coverartarchive.org/x"),
                            provider("https://thumb.wikimedia.org/y"))

    def test_transient_failure_retries_later_but_only_once(self):
        check = Mock(side_effect=[("http_429", 12), ("image_response_ok", 0), ("http_429", 3)])
        pause = Mock()
        self.assertEqual(live_batch(["x", "y"], check, pause),
                         {"x": "http_429", "y": "image_response_ok"})
        self.assertEqual([c.args[0] for c in check.call_args_list], ["x", "y", "x"])
        self.assertEqual([c.args[0] for c in pause.call_args_list], [12, .4, 3])

    def test_long_provider_cooldown_does_not_request_rest(self):
        check = Mock(return_value=("http_429", 120))
        pause = Mock()
        self.assertEqual(live_batch(["x", "y"], check, pause),
                         {"x": "http_429", "y": "deferred_provider_cooldown"})
        check.assert_called_once_with("x")
        pause.assert_not_called()

    def test_retry_after_accepts_seconds_dates_and_fallback(self):
        self.assertEqual(retry_seconds("16"), 16)
        self.assertEqual(retry_seconds("Thu, 01 Jan 1970 00:01:00 GMT", now=5), 55)
        self.assertEqual(retry_seconds("bad"), 3)
