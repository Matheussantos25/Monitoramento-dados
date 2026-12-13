"""Streamlit component for workout clocks."""
from pathlib import Path
import streamlit.components.v1 as components

# Preserve imports from app versions still running during a rolling deployment.
from solem_workout_timing import (
    apply_timing_event, duration_minutes, duration_seconds, record_duration_seconds,
)

_assets = Path(__file__).resolve().parent / "assets" / "workout_timer"
if not (_assets / "index.html").is_file():
    raise FileNotFoundError(_assets / "index.html")

_timer = components.declare_component("solem_workout_timer", path=str(_assets))


def workout_timer(exercise, rest_seconds, can_apply, has_rest):
    return _timer(exercise=exercise, rest_seconds=rest_seconds, can_apply=can_apply,
                  has_rest=has_rest, key=f"workout_clock_{exercise}", default=None)
