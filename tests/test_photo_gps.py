from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from scripts import check_photo_gps as audit


class PhotoGpsTests(unittest.TestCase):
    def test_distinguish_absent_distant_and_usable_without_mutating_media(self):
        track = [[42, 9], [42.01, 9]]
        when = "2024-05-01T00:00:00Z"
        saved = [{"time": audit.journal.timestamp(when)}]
        row = {"created_at": when, "activity_id": 123}
        for location, result in [(None, "absent"), ([0, 0], "absent"),
                                 (["42", "9"], "unexpected"), ([44, 9], "far"),
                                 ([9, 42.005], "new"), ([42.005, 9], "new")]:
            current = [dict(row, location=location)]
            self.assertEqual(audit.compare(saved, current, "123", track), {result: 1})
        self.assertEqual(audit.compare(saved, [row, row], "123", track), {"unmatched": 1})
        self.assertEqual(audit.compare(saved, [row], "456", track), {"unmatched": 1})
        self.assertEqual(audit.compare(saved * 2, [row], "123", track), {"unmatched": 2})
        self.assertEqual(list(saved[0]), ["time"])

    def test_read_only_photo_list_and_aggregate_output(self):
        when = "2024-05-01T00:00:00Z"
        trip = dict(media=[dict(time=audit.journal.timestamp(when), lat=42, lon=9)],
                    links=["123"], tracks=[[[42, 9], [42.01, 9]]])
        api = Mock()
        api.get.return_value = [dict(created_at=when, location=[42, 9], caption="Private")]
        output = StringIO()
        with patch.object(audit.preview, "sessions", return_value={"mom": 1}), \
                patch.object(audit.preview, "snapshot", return_value=trip), redirect_stdout(output):
            audit.report("Island", "mom", [SimpleNamespace(path=Path("123.route"))], {"mom": 1}, api)
        api.get.assert_called_once_with("/activities/123/photos", photo_sources="true", size=1600)
        self.assertIn("1 still near", output.getvalue())
        self.assertNotRegex(output.getvalue(), "Private|123|42|2024")
