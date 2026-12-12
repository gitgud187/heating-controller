"""Overheating: a room well above its target for a while, the sign of a valve held open."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from .demand import RoomStatus

if TYPE_CHECKING:
    from collections.abc import Iterable, Mapping
    from datetime import datetime

    from .config import OverheatConfig
    from .demand import RoomAssessment

# Rooms whose thermostat is heating; an off thermostat or an open window has a low target
# on purpose and is never "overheating".
HEATING = frozenset(
    {RoomStatus.SATISFIED, RoomStatus.SERVED, RoomStatus.WAITING_FOR_VALVE, RoomStatus.BLOCKED}
)


# A room that has cooled this far below its warmest point since the clock started is not held
# warm: the valve position can be a stale reading (a setpoint-only valve reports it only while
# it moves), but a falling temperature is not.
COOLING_K = 0.1


@dataclass(frozen=True, slots=True)
class OverheatClock:
    """Since when a room has been over its target, and how far over at most since then."""

    start: datetime
    peak_k: float


def track_overheat(
    since: Mapping[str, OverheatClock],
    rooms: Iterable[RoomAssessment],
    now: datetime,
    config: OverheatConfig,
) -> tuple[dict[str, OverheatClock], frozenset[str]]:
    """
    Update when each room went over its target by more than `above_k`.

    Only a room whose valve is open counts: that is a valve held open. A room that is merely
    cooling down after a setback has a closed valve, and one that is visibly cooling is not held
    warm whatever the valve position says, so its clock restarts. Returns the new clocks and the
    rooms that have been over for at least `after`. A room that is not heating (excluded,
    thermostat off, window open) loses its clock.
    """
    clocks: dict[str, OverheatClock] = {}
    for room in rooms:
        if room.error_k is None or room.status not in HEATING or not room.valve.open:
            continue
        over_k = -room.error_k
        if over_k <= config.above_k:
            continue
        previous = since.get(room.name)
        if previous is None or over_k <= previous.peak_k - COOLING_K:
            clocks[room.name] = OverheatClock(now, over_k)
        else:
            clocks[room.name] = OverheatClock(previous.start, max(previous.peak_k, over_k))
    overheating = frozenset(
        name for name, clock in clocks.items() if now - clock.start >= config.after
    )
    return clocks, overheating
