"""Member use cases (business layer).

Data access goes through MemberRepository (refactoring B1).
"""
from django.core.exceptions import ValidationError

from members.models import Member
from members.repositories import MemberRepository

members = MemberRepository()


def add_member(member_id: str, name: str, repository: MemberRepository | None = None) -> Member:
    """Register a new member (BR-03): non-blank, unique ID; starts as first purchase."""
    repository = repository or members
    member = Member(member_id=member_id, name=name)
    member.clean()
    if repository.exists(member.member_id):
        raise ValidationError(
            f"Member ID {member.member_id} already existed. Please input again")
    return repository.save(member)


def get_member(member_id: str, repository: MemberRepository | None = None) -> Member | None:
    return (repository or members).get(member_id)
