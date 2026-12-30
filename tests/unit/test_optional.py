from doublex import assert_that
from hamcrest import contains, is_

from cmdweaver import basic_types
from cmdweaver.optional import Optional


class TestOptional:
    def test_stores_its_parts_in_order(self):
        version = basic_types.IntegerType(name="version")

        group = Optional("--version", version)

        assert_that(list(group.parts), contains("--version", version))

    def test_size_is_the_number_of_parts(self):
        group = Optional("--version", basic_types.IntegerType(name="version"))

        assert_that(group.size, is_(2))

    def test_is_represented_between_brackets(self):
        group = Optional("--version", basic_types.IntegerType(name="version"))

        assert_that(str(group), is_("[--version <version>]"))
