"""Abstract base scraper interface."""
from __future__ import annotations

from abc import ABC, abstractmethod

from app.schemas.scraper import ScrapedJob


class BaseScraper(ABC):
    """All site-specific scrapers implement this interface."""

    name: str = "base"

    @abstractmethod
    def can_handle(self, url: str) -> bool:
        """Return True if this scraper knows how to handle the given URL."""
        ...

    @abstractmethod
    async def scrape(self, url: str) -> ScrapedJob:
        """Scrape the URL and return a ScrapedJob (best-effort, fields may be None)."""
        ...
