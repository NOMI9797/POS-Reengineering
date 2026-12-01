"""Refactoring B1: MemberRepository replaces the memberMap / load() / store()
inside legacy MemberManager."""
from django.core.exceptions import ValidationError
from django.test import SimpleTestCase, TestCase

from members.models import Member
from members.repositories import MemberRepository
from members.services import add_member, get_member


class MemberRepositoryTests(TestCase):

    def setUp(self):
        self.repository = MemberRepository()

    def test_save_then_find_by_member_id(self):
        self.repository.save(Member(member_id="X437F356", name="Suraj Sharma", loyalty_points=250))
        self.assertEqual(self.repository.get("X437F356").loyalty_points, 250)

    def test_member_ids_are_case_sensitive_as_in_legacy(self):
        self.repository.save(Member(member_id="X437F356", name="Suraj Sharma"))
        self.assertIsNone(self.repository.get("x437f356"))

    def test_exists(self):
        self.repository.save(Member(member_id="X437F356", name="Suraj Sharma"))
        self.assertTrue(self.repository.exists(" X437F356 "))
        self.assertFalse(self.repository.exists("NOBODY"))

    def test_changes_to_a_member_are_saved(self):
        member = self.repository.save(Member(member_id="A1", name="A", loyalty_points=150, has_purchased=True))
        member.redeem(13)
        member.record_purchase(7)
        self.repository.save(member)
        self.assertEqual(self.repository.get("A1").loyalty_points, 144)


class FakeMemberRepository:
    def __init__(self):
        self.rows = {}

    def exists(self, member_id):
        return member_id in self.rows

    def get(self, member_id):
        return self.rows.get(member_id)

    def save(self, member):
        self.rows[member.member_id] = member
        return member


class MemberServiceWithoutDatabaseTests(SimpleTestCase):

    def test_add_member_through_a_fake_repository(self):
        fake = FakeMemberRepository()
        add_member("A0001", "New Member", repository=fake)
        self.assertTrue(get_member("A0001", repository=fake).is_first_purchase)

    def test_duplicate_rule_through_a_fake_repository(self):
        fake = FakeMemberRepository()
        add_member("A0001", "New Member", repository=fake)
        with self.assertRaisesMessage(ValidationError, "Member ID A0001 already existed. Please input again"):
            add_member("A0001", "Again", repository=fake)
