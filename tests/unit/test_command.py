import pytest
from doublex import assert_that
from hamcrest import is_

from cmdweaver import basic_types
from cmdweaver.command import Command
from cmdweaver.optional import Optional


class _IgnoredContext:
    def is_default(self) -> bool:
        return True

    def has_name(self, name: str) -> bool:
        return False


class TestCommand:
    def test_allows_assigning_a_command_id(self):
        command = Command(["k1", "k2"], cmd_id="cmd_id1")

        assert_that(command.cmd_id, is_("cmd_id1"))

    def test_rejects_mandatory_slot_after_optional_group(self):
        with pytest.raises(ValueError):
            Command(["deploy", Optional("--version", basic_types.IntegerType(name="version")), "now"])

    def test_rejects_optional_dynamic_slot_without_name(self):
        with pytest.raises(ValueError):
            Command(["deploy", Optional("--version", basic_types.IntegerType())])

    def test_matches_when_trailing_optional_group_is_absent(self):
        command = Command(
            [
                "deploy",
                basic_types.StringType(name="env"),
                Optional("--version", basic_types.IntegerType(name="version")),
            ]
        )

        assert_that(command.match(["deploy", "prod"], _IgnoredContext()), is_(True))

    def test_matches_when_trailing_optional_group_is_fully_present(self):
        command = Command(
            [
                "deploy",
                basic_types.StringType(name="env"),
                Optional("--version", basic_types.IntegerType(name="version")),
            ]
        )

        assert_that(
            command.match(["deploy", "prod", "--version", "5"], _IgnoredContext()),
            is_(True),
        )

    def test_does_not_match_when_optional_group_is_half_present(self):
        command = Command(
            [
                "deploy",
                basic_types.StringType(name="env"),
                Optional("--version", basic_types.IntegerType(name="version")),
            ]
        )

        assert_that(
            command.match(["deploy", "prod", "--version"], _IgnoredContext()),
            is_(False),
        )

    def test_shows_optional_groups_in_its_representation(self):
        command = Command(
            [
                "deploy",
                basic_types.StringType(name="env"),
                Optional("--version", basic_types.IntegerType(name="version")),
            ]
        )

        assert_that(str(command), is_("deploy <env> [--version <version>]"))
