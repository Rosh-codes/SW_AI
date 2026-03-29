"""
tools/datetime_tool.py
----------------------
Provides current date/time information and timezone-aware conversions.

No external dependencies — uses Python's stdlib ``datetime`` and ``zoneinfo``
(Python 3.9+) for timezone handling.
"""

from __future__ import annotations

import datetime
from typing import Any, Dict, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from base_tool import BaseTool

_DEFAULT_FMT = "%A, %d %B %Y  %H:%M:%S %Z"


class DateTimeTool(BaseTool):
    """
    Returns the current date and time, optionally in a specified timezone.

    Accepts standard IANA timezone identifiers such as 'America/New_York',
    'Europe/London', 'Asia/Tokyo', or 'UTC'.
    """

    @property
    def name(self) -> str:
        return "get_datetime"

    @property
    def description(self) -> str:
        return (
            "Returns the current date and time. An optional IANA timezone "
            "identifier (e.g. 'America/New_York', 'Europe/Paris', 'Asia/Tokyo', 'UTC') "
            "can be provided to get the time in that region. "
            "If no timezone is given, UTC is used."
        )

    def execute(self, timezone: Optional[str] = None) -> str:
        """
        Args:
            timezone: Optional IANA timezone string, e.g. 'America/Chicago'.
                      Defaults to 'UTC' when omitted or empty.

        Returns:
            A human-readable date/time string with timezone label.
        """
        tz_name = (timezone or "UTC").strip()

        try:
            tz = ZoneInfo(tz_name)
        except ZoneInfoNotFoundError:
            # Give a helpful suggestion and fall back to UTC
            return (
                f"Error: '{tz_name}' is not a recognised timezone identifier. "
                "Use IANA format, e.g. 'America/New_York', 'Europe/Berlin', 'UTC'."
            )

        now       = datetime.datetime.now(tz=tz)
        formatted = now.strftime(_DEFAULT_FMT)

        # Extra context that may be useful to the LLM / user
        day_of_year = now.timetuple().tm_yday
        week_number = now.isocalendar().week
        utc_offset  = now.utcoffset()
        offset_hrs  = utc_offset.total_seconds() / 3600 if utc_offset else 0
        offset_str  = f"UTC{'+' if offset_hrs >= 0 else ''}{offset_hrs:g}h"

        return (
            f"Current date/time ({tz_name} – {offset_str}):\n"
            f"  {formatted}\n"
            f"  Week {week_number} of the year, day {day_of_year}/365"
        )

    def get_declaration(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "parameters": {
                "type": "object",
                "properties": {
                    "timezone": {
                        "type": "string",
                        "description": (
                            "IANA timezone identifier, e.g. 'America/New_York', "
                            "'Europe/London', 'Asia/Singapore'. "
                            "Omit or pass 'UTC' for Coordinated Universal Time."
                        ),
                    }
                },
                "required": [],
            },
        }
