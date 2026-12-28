"""
Build aiogram's type validators on first use instead of all at import.

While it is imported, aiogram.types builds a pydantic validator for each of its
several hundred types, including those the bot never meets. That costs 60-340 MB of
RAM, depending on aiogram and pydantic versions, and a few seconds of startup.

Import this module before anything else imports aiogram.
To turn it off, set lazy_types = false under [aiogram] in config.toml.
"""
import sys
import warnings
from typing import Any

from pydantic import BaseModel

from config_reader import AiogramConfig, get_config


def _is_enabled() -> bool:
    try:
        return get_config(model=AiogramConfig, root_key="aiogram").lazy_types
    except (KeyError, FileNotFoundError):
        return AiogramConfig().lazy_types


def _install() -> None:
    if "aiogram" in sys.modules:
        warnings.warn(
            "lazy_aiogram must be imported before aiogram, it has no effect now",
            stacklevel=3,
        )
        return

    original = BaseModel.__dict__["model_rebuild"]
    namespace: dict[str, Any] = {}
    postponed: list[type[BaseModel]] = []

    def postpone(cls: type[BaseModel], *, _types_namespace: Any = None, **kwargs: Any) -> Any:
        if not _types_namespace or not cls.__module__.startswith("aiogram.types"):
            return original.__func__(cls, _types_namespace=_types_namespace, **kwargs)
        namespace.update(_types_namespace)
        postponed.append(cls)
        return None

    BaseModel.model_rebuild = classmethod(postpone)  # type: ignore[assignment, method-assign]
    try:
        import aiogram.types
    finally:
        BaseModel.model_rebuild = original  # type: ignore[method-assign]

    if not postponed:
        return  # this aiogram version does not build its types at import

    from aiogram.methods.base import Response, TelegramMethod
    from aiogram.types.base import TelegramObject

    def rebuild(
        cls: type[BaseModel],
        *,
        force: bool = False,
        raise_errors: bool = True,
        _types_namespace: Any = None,
        **_: Any,
    ) -> Any:
        # pydantic calls this by itself when a type that is not built yet is first used
        names = {**vars(sys.modules[cls.__module__]), **namespace, **(_types_namespace or {})}
        return original.__func__(
            cls, force=force, raise_errors=raise_errors, _types_namespace=names
        )

    bases = (TelegramObject, TelegramMethod, Response)
    for base in bases:
        base.model_rebuild = classmethod(rebuild)  # type: ignore[assignment, method-assign]

    try:
        aiogram.types.User.model_validate({"id": 1, "is_bot": False, "first_name": "test"})
    except Exception as error:
        # Internals changed in a newer release: build everything, as aiogram itself does
        warnings.warn(
            f"lazy_aiogram does not support the installed versions: {error!r}",
            stacklevel=3,
        )
        for base in bases:
            del base.model_rebuild
        for model in postponed:
            model.model_rebuild(_types_namespace=namespace)


if _is_enabled():
    _install()
