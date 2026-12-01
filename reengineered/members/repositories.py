"""Data access for members (refactoring B1). Replaces the file handling in
legacy MemberManager (``load()``, ``store()``, ``memberMap``)."""
from core.repository import Repository
from members.models import Member


class MemberRepository(Repository[Member]):
    model = Member
    key = "member_id"      # member ids stay case-sensitive, as in legacy
