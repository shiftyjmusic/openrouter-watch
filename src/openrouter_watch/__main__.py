from __future__ import annotations

from collections.abc import Sequence


def main(argv: Sequence[str] | None = None) -> int:
    from .cli import app

    if argv is None:
        app()
        return 0
    app(args=list(argv))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
