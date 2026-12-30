from __future__ import annotations

from typing import TYPE_CHECKING, TypeAlias

if TYPE_CHECKING:
    from cmdweaver.basic_types import BaseType

    OptionalPart: TypeAlias = "str | BaseType"


class Optional:
    def __init__(self, *parts: OptionalPart) -> None:
        self.parts: tuple[OptionalPart, ...] = parts

    @property
    def size(self) -> int:
        return len(self.parts)

    def __str__(self) -> str:
        return f"[{' '.join(str(part) for part in self.parts)}]"
