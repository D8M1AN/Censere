"""Configuration for the SEC EDGAR IPO scraper."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

USER_AGENT_ENV = "SEC_USER_AGENT"


@dataclass
class ScraperConfig:
    """Runtime settings.

    user_agent
        SEC requires a descriptive User-Agent with contact details, e.g.
        ``"Jane Doe Research jane.doe@example.com"``. If not given, it is read
        from the ``SEC_USER_AGENT`` environment variable.
    cache_dir
        Folder where raw SEC responses are cached on disk.
    max_requests_per_second
        SEC's fair-access policy allows at most 10 requests/second; we stay below it.
    api_cache_ttl_hours
        How long JSON API responses (data.sec.gov) are reused before re-downloading.
        Archive documents (filings) are immutable and cached forever.
    """

    user_agent: str | None = None
    cache_dir: Path = Path(".sec_cache")
    max_requests_per_second: float = 8.0
    max_retries: int = 5
    timeout: float = 60.0
    api_cache_ttl_hours: float | None = 24.0
    # Use the company's XBRL instance document to look for company-specific
    # extension concepts when the standard taxonomy concepts are missing.
    use_instance_fallback: bool = True
    # If neither the prospectus nor a pre-IPO annual report discloses
    # employees, use the first post-IPO annual report (clearly flagged).
    allow_post_ipo_employee_fallback: bool = True

    def resolved_user_agent(self) -> str:
        ua = self.user_agent or os.environ.get(USER_AGENT_ENV)
        if not ua or "@" not in ua:
            raise ValueError(
                "SEC requires a User-Agent with contact information. Pass "
                "ScraperConfig(user_agent='Your Name your.email@domain.com') or set the "
                f"{USER_AGENT_ENV} environment variable."
            )
        return ua.strip()
