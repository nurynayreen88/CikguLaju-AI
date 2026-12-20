from unittest import TestCase
from roster_reconcile import reconcile, Source


class Reconcile(TestCase):
    def sample(self):
        return [Source(str(i), 'telegram', i<=7, True) for i in range(1,20)]

    def test_all_nineteen_retained_without_fabricating_email(self):
        d=reconcile(self.sample(),{str(i) for i in range(1,19)})
        self.assertEqual(len(d['rakan_email_enrolment']),7)
        self.assertEqual(len(d['rakan_ownership_pending']),12)
        self.assertEqual(d['missing_in_stage'],{'19'})
        self.assertTrue(all(x.scope=='rakan-download' for x in d['rakan_ownership_pending']))

    def test_recent_registry_is_canonical_and_does_not_grant_new_users(self):
        recent=Source('1000000000000000002','web',True,False)
        d=reconcile(self.sample()+[recent],{'1','21'})
        self.assertIn(recent.subject,d['missing_in_stage'])
        self.assertNotIn(recent.subject,d['rakan_email_enrolment'])
        self.assertEqual(d['unexpected_in_stage_review_only'],{'21'})

    def test_conflicting_immutable_id_never_mapped_by_email(self):
        for rows in ([Source('9','web',True,True)],self.sample()+[Source('1','telegram',True,False)]):
            with self.subTest(), self.assertRaises(ValueError):
                reconcile(rows,set())
