"""Validate shared constructor options before Qt can coerce them."""


def _check_flags(**flags: bool) -> None:
    for name, value in flags.items():
        if not isinstance(value, bool):
            raise TypeError(f"{name} must be a boolean")


def _check_size(name: str, size: int | None) -> None:
    if size is not None and (type(size) is not int or size < 1):
        raise ValueError(f"{name} must be a positive integer or None")
