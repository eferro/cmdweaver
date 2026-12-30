from __future__ import annotations

from collections.abc import Callable
from typing import TYPE_CHECKING, Any, TypeAlias

from cmdweaver.basic_types import OptionsType
from cmdweaver.exceptions import ArgumentError
from cmdweaver.optional import Optional

if TYPE_CHECKING:
    from cmdweaver.basic_types import BaseType
    from cmdweaver.interpreter import Context

    KeywordDefinition: TypeAlias = "str | BaseType | Optional"


class KeywordType:
    def __init__(self, name: str) -> None:
        self.name = name

    def complete(self, token: str, tokens: list[str], context: Context) -> list[tuple[str, bool]]:
        if self.name.startswith(token):
            return [(self.name, True)]
        return []

    def match(self, word: str, context: Context, partial_line: list[str] | None = None) -> bool:
        return word == self.name

    def partial_match(self, word: str, context: Context, partial_line: list[str] | None = None) -> bool:
        return bool(self.name.startswith(word))

    def __str__(self) -> str:
        return f"{self.name}"


class Command:
    def __init__(
        self,
        keywords: list[KeywordDefinition],
        command_function: Callable[..., Any] | None = None,
        help: str | None = None,
        context_name: str | None = None,
        always: bool = False,
        cmd_id: str | None = None,
    ) -> None:
        self._validate_trailing_optionals(keywords)
        self.definitions: list[KeywordType | BaseType] = []
        self._flat_keywords: list[str | BaseType] = []
        self._optional_groups: list[Optional] = []
        self._mandatory_count = 0
        for definition in keywords:
            if isinstance(definition, Optional):
                self._optional_groups.append(definition)
                for part in definition.parts:
                    self._flat_keywords.append(part)
                    self.definitions.append(self._slot_for(part))
            else:
                self._flat_keywords.append(definition)
                self.definitions.append(self._slot_for(definition))
                self._mandatory_count += 1

        self._valid_arities = self._compute_valid_arities()
        self.keywords = keywords
        self.command_function = command_function
        self.help = help
        self.context_name = context_name
        self.always = always
        self.cmd_id = cmd_id

    @staticmethod
    def _slot_for(definition: str | BaseType) -> KeywordType | BaseType:
        if isinstance(definition, str):
            return KeywordType(definition)
        return definition

    def _compute_valid_arities(self) -> list[int]:
        arities = [self._mandatory_count]
        running = self._mandatory_count
        for group in self._optional_groups:
            running += group.size
            arities.append(running)
        return arities

    @staticmethod
    def _validate_trailing_optionals(keywords: list[KeywordDefinition]) -> None:
        seen_optional = False
        for definition in keywords:
            if isinstance(definition, Optional):
                seen_optional = True
                Command._validate_optional_dynamic_slots_have_name(definition)
            elif seen_optional:
                raise ValueError(
                    "mandatory slots cannot follow an Optional group; "
                    "optional groups must be trailing"
                )

    @staticmethod
    def _validate_optional_dynamic_slots_have_name(group: Optional) -> None:
        for part in group.parts:
            if not isinstance(part, str) and not getattr(part, "name", None):
                raise ValueError(
                    "dynamic slots inside an Optional group must have a 'name'"
                )

    def __lt__(self, other: Command) -> bool:
        return self.__str__().__lt__(other.__str__())

    def __str__(self) -> str:
        return " ".join(str(token_definition) for token_definition in self.keywords)

    def __repr__(self) -> str:
        return str(self)

    def normalize_tokens(self, tokens: list[str], context: Context) -> list[str]:
        result: list[str] = []
        for index, word in enumerate(tokens):
            definition_for_that_index = self._flat_keywords[index]
            if self._is_keyword(definition_for_that_index):
                result.append(definition_for_that_index)  # type: ignore[arg-type]
            else:
                result.append(self._expand_parameter(self.definitions[index], word, tokens, context))
        return result

    def _match_word(self, index: int, word: str, context: Context, partial_line: list[str]) -> bool:
        definition = self.definitions[index]
        if isinstance(definition, KeywordType):
            return definition.match(word, context, partial_line=partial_line)
        else:
            word = self._expand_parameter(self.definitions[index], word, partial_line, context)
            return self.definitions[index].match(word, context, partial_line=partial_line)

    def _expand_parameter(
        self, definition: KeywordType | BaseType, word: str, tokens: list[str], context: Context
    ) -> str:
        completions = definition.complete(word, tokens, context)
        if len(completions) == 1:
            return completions[0][0]
        return word

    def _partial_match(self, index: int, word: str, context: Context, partial_line: list[str]) -> bool:
        return self.definitions[index].partial_match(word, context, partial_line=partial_line)

    def partial_match(self, tokens: list[str], context: Context) -> bool:
        if len(tokens) > max(self._valid_arities):
            return False

        for index, word in enumerate(tokens):
            if index == len(tokens) - 1:
                if not self._partial_match(index, word, context, partial_line=tokens):
                    return False
            else:
                if not self._match_word(index, word, context, partial_line=tokens):
                    return False

        return True

    def context_match(self, context: Context) -> bool:
        if self.always:
            return True

        if self.context_name and context.is_default():
            return False

        if not self.context_name and context.is_default():
            return True

        if self.context_name is None:
            return False

        return context.has_name(self.context_name)

    def match(self, tokens: list[str], context: Context) -> bool:
        if not self.context_match(context):
            return False
        if len(tokens) not in self._valid_arities:
            return False
        return all(self._match_word(index, word, context, partial_line=tokens) for index, word in enumerate(tokens))

    def structural_match(self, tokens: list[str], context: Context) -> bool:
        if not self.context_match(context):
            return False
        if len(tokens) not in self._valid_arities:
            return False
        for index, word in enumerate(tokens):
            definition = self.definitions[index]
            if isinstance(definition, KeywordType) and not definition.match(word, context, partial_line=tokens):
                return False
        return True

    def validate_arguments(self, tokens: list[str], context: Context) -> list[ArgumentError]:
        errors: list[ArgumentError] = []
        for index, word in enumerate(tokens):
            definition = self.definitions[index]
            if isinstance(definition, KeywordType):
                continue
            expanded_word = self._expand_parameter(definition, word, tokens, context)
            if not definition.match(expanded_word, context, partial_line=tokens):
                valid_options = (
                    list(definition.get_valid_options())
                    if isinstance(definition, OptionsType)
                    else None
                )
                errors.append(
                    ArgumentError(
                        index=index,
                        name=getattr(definition, "name", None),
                        value=word,
                        slot_str=str(definition),
                        valid_options=valid_options,
                    )
                )
        return errors

    def matching_parameters(self, tokens: list[str]) -> list[str]:
        parameters: list[str] = []
        for index in range(min(len(tokens), self._mandatory_count)):
            if not isinstance(self._flat_keywords[index], str):
                parameters.append(tokens[index])
        return parameters

    def matching_kwargs(self, tokens: list[str]) -> dict[str, str]:
        kwargs: dict[str, str] = {}
        offset = self._mandatory_count
        for group in self._optional_groups:
            if offset >= len(tokens):
                break
            for part in group.parts:
                token = tokens[offset]
                if not isinstance(part, str):
                    kwargs[part.name] = token  # type: ignore[index]
                offset += 1
        return kwargs

    def execute(self, *args: Any, **kwargs: Any) -> Any:
        if self.command_function:
            return self.command_function(*args, **kwargs)
        return None

    def complete(self, tokens: list[str], context: Context) -> list[str]:
        definition, token = self._select_token_to_complete(tokens)
        return self.completions(definition, token, tokens, context)

    def completions(self, definition: KeywordDefinition, token: str, tokens: list[str], context: Context) -> list[str]:
        if self._is_keyword(definition):
            raw_completions: list[Any] = self._complete_keyword(definition, token, tokens, context)  # type: ignore[arg-type]
        else:
            raw_completions = definition.complete(token, tokens, context)  # type: ignore[union-attr]

        completions: list[str] = []
        for completion in raw_completions:
            if isinstance(completion, tuple):
                completions.append(completion[0] + (" " if completion[1] else ""))
            else:
                completions.append(completion.strip() + " ")

        return [completion.strip() if self._is_last_token(tokens) else completion for completion in completions]

    def _complete_keyword(self, definition: str, token: str, tokens: list[str], context: Context) -> list[str]:
        if definition == token:
            if not self.match(tokens, context):
                return [token]
        elif definition.startswith(token):
            return [definition]

        return []

    def _is_last_token(self, tokens: list[str]) -> bool:
        return len(tokens) == max(self._valid_arities)

    def _select_token_to_complete(self, tokens: list[str]) -> tuple[KeywordDefinition, str]:
        if not tokens:
            return (self._flat_keywords[0], "")
        else:
            return (self._flat_keywords[len(tokens) - 1], tokens[-1])

    def _is_keyword(self, definition: KeywordDefinition) -> bool:
        return isinstance(definition, str)
