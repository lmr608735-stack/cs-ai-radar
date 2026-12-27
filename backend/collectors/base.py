from __future__ import annotations

from abc import ABC, abstractmethod

import httpx

from backend.models import RadarItem


class BaseCollector(ABC):
    source_name: str

    @abstractmethod
    async def collect(self, client: httpx.AsyncClient) -> list[RadarItem]:
        """Collect latest CS & AI items from the upstream platform."""
        raise NotImplementedError
