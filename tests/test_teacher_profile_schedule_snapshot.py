from unittest import TestCase
from unittest.mock import patch

from web import teacher_profile_store as store


class TeacherProfileScheduleSnapshot(TestCase):
    args = ("https://example.supabase.co", "fixture", 123)

    def test_uses_one_fresh_teacher_record_per_call_without_resurrecting_legacy(self):
        row = {
            "school_name": "Sekolah Contoh",
            "class_profiles": [{"name": "2 Bestari", "students": 22, "timetable": []}],
            "updated_at": "v1",
        }
        with patch.object(store, "_profile_record", side_effect=[row, {**row, "updated_at": "v2"}]) as read,              patch.object(store, "_get_one") as legacy:
            profile, schedule = store.get_profile_and_schedule(*self.args)
            read.assert_called_once_with(*self.args, opener=None)
            self.assertEqual(profile["class_names"], ["2 Bestari"])
            self.assertEqual((profile["version"], schedule), ("v1", {"entries": [], "version": "v1"}))
            newer_profile, newer_schedule = store.get_profile_and_schedule(*self.args)
            self.assertEqual((newer_profile["version"], newer_schedule["version"]), ("v2", "v2"))
            self.assertEqual(read.call_count, 2)
            legacy.assert_not_called()

    def test_legacy_read_is_still_for_same_teacher_and_retains_aliases(self):
        row = {"class_names": ["2 Bestari"], "timetable_subject_aliases": {"math": "Matematik"}, "updated_at": "v1"}
        entries = [{"day": "Isnin", "class_name": "2 Bestari", "subject": "math",
                    "start": "09:00", "end": "09:30"}]
        with patch.object(store, "_profile_record", return_value=row) as read,              patch.object(store, "_get_one", return_value={"entries": entries}) as legacy:
            profile, schedule = store.get_profile_and_schedule(*self.args)
            read.assert_called_once_with(*self.args, opener=None)
            legacy.assert_called_once_with(self.args[0], self.args[1], "teacher_timetables", self.args[2],
                                           "telegram_user_id,entries,updated_at", opener=None)
        self.assertEqual(profile["class_names"], ["2 Bestari"])
        self.assertEqual(schedule["entries"][0]["subject"], "Matematik")
