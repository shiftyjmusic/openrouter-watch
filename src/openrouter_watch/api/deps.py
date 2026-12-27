from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request

from ..services import Services


def get_services(request: Request) -> Services:
    services: Services | None = getattr(request.app.state, "services", None)
    if services is None:
        raise RuntimeError("Application services are not initialised.")
    return services


ServicesDep = Annotated[Services, Depends(get_services)]
