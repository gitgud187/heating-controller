from __future__ import annotations

from datetime import timedelta

from custom_components.heating_controller.engine.config import EngineConfig, OverheatConfig
from custom_components.heating_controller.engine.demand import (
    RoomAssessment,
    RoomState,
    assess_room,
)
from custom_components.heating_controller.engine.model import ThermostatMode
from custom_components.heating_controller.engine.overheat import OverheatClock, track_overheat

from .factories import NOW, moes, room

CONFIG = OverheatConfig()


def assessed(wall: float, mode: ThermostatMode = ThermostatMode.HEAT) -> RoomAssessment:
    snap = room("bedroom", wall=wall, mode=mode)
    return assess_room(snap, RoomState(), NOW, EngineConfig())


def test_overheating_after_half_an_hour() -> None:
    clocks, hot = track_overheat({}, [assessed(23.0)], NOW, CONFIG)
    assert clocks == {"bedroom": OverheatClock(NOW, 2.0)}
    assert hot == frozenset()
    later = NOW + timedelta(minutes=30)
    clocks, hot = track_overheat(clocks, [assessed(23.0)], later, CONFIG)
    assert hot == {"bedroom"}


def test_cooling_down_or_switching_off_resets() -> None:
    clocks = {"bedroom": OverheatClock(NOW - timedelta(hours=1), 2.0)}
    assert track_overheat(clocks, [assessed(22.4)], NOW, CONFIG) == ({}, frozenset())
    off = assessed(23.0, ThermostatMode.OFF)
    assert track_overheat(clocks, [off], NOW, CONFIG) == ({}, frozenset())


def test_a_room_cooling_down_with_a_closed_valve_is_not_overheating() -> None:
    snap = room("bedroom", wall=23.0, valve=moes(heating=False, position=0.0))
    cooling = assess_room(snap, RoomState(), NOW, EngineConfig())
    clocks = {"bedroom": OverheatClock(NOW - timedelta(hours=1), 2.0)}
    assert track_overheat(clocks, [cooling], NOW, CONFIG) == ({}, frozenset())


def test_a_room_that_is_visibly_cooling_is_not_held_warm_by_a_stale_valve_reading() -> None:
    """A setpoint-only valve can report its last open position for hours after it closed."""
    start = NOW - timedelta(minutes=40)
    clocks = {"bedroom": OverheatClock(start, 2.0)}
    clocks, hot = track_overheat(clocks, [assessed(22.9)], NOW, CONFIG)
    assert hot == frozenset()
    assert clocks == {"bedroom": OverheatClock(NOW, 1.9)}


def test_a_flat_temperature_keeps_the_clock_running() -> None:
    start = NOW - timedelta(minutes=40)
    clocks = {"bedroom": OverheatClock(start, 2.0)}
    clocks, hot = track_overheat(clocks, [assessed(23.05)], NOW, CONFIG)
    assert hot == {"bedroom"}
    assert clocks["bedroom"].start == start
