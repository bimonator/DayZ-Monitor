# -*- coding: utf-8 -*-
"""Tests ohne Netzwerk und ohne installierte Pakete:  python -m unittest"""

import json
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.modules.setdefault("a2s", types.SimpleNamespace(info=None))

import dayz_monitor
import dayz_report

INFO = types.SimpleNamespace(ping=0.042, player_count=5, max_players=60, server_name="Test")


class Query(unittest.TestCase):

    def test_one_lost_packet_is_not_an_outage(self):
        with mock.patch.object(dayz_monitor.a2s, "info", side_effect=[TimeoutError("lost"), INFO]):
            self.assertEqual(dayz_monitor.query_server("ip", 1, 1)["players"], 5)

    def test_two_failures_are_an_outage(self):
        with mock.patch.object(dayz_monitor.a2s, "info", side_effect=TimeoutError("lost")) as info:
            self.assertEqual(dayz_monitor.query_server("ip", 1, 1), {"error": "lost"})
        self.assertEqual(info.call_count, 2)


class Files(unittest.TestCase):

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "file")

    def write(self, text):
        with open(self.path, "w", encoding="utf-8") as f:
            f.write(text)

    def test_empty_log_gets_a_header_and_existing_data_stays(self):
        self.write("")
        dayz_monitor.init_log_file(self.path)
        dayz_monitor.log_entry(self.path, "online", 42.0, 5, 60)
        dayz_monitor.init_log_file(self.path)
        self.assertEqual([r["players"] for r in dayz_report.load_rows(self.path)], [5])

    def test_config_that_is_not_an_object_is_ignored(self):
        self.write("[1, 2]")
        self.assertEqual(dayz_monitor.read_config(dayz_monitor.Path(self.path)), {})

    def test_location_is_looked_up_once_per_server(self):
        answer = mock.Mock()
        answer.json.return_value = {"status": "success", "city": "Berlin", "lat": 52.5, "lon": 13.4}
        with mock.patch.object(dayz_report, "requests") as requests:
            requests.get.return_value = answer
            dayz_report.lookup_location("192.0.2.1", self.path)
            dayz_report.lookup_location("192.0.2.1", self.path)
            self.assertEqual(requests.get.call_count, 1)
            requests.get.side_effect = OSError("offline")
            self.assertIsNone(dayz_report.lookup_location("192.0.2.2", self.path))

    def test_old_location_cache_still_works_offline(self):
        self.write(json.dumps({"city": "Berlin"}))
        with mock.patch.object(dayz_report, "requests", None):
            self.assertEqual(dayz_report.lookup_location("192.0.2.1", self.path)["city"], "Berlin")


if __name__ == "__main__":
    unittest.main()
