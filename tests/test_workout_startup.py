"""Simulate an update with an old or unavailable workout component."""
import sys
from types import ModuleType

from streamlit.testing.v1 import AppTest

STAIRS = "Subida Escada (Andares)"


def open_stairs(monkeypatch, timer):
    monkeypatch.setenv("SOLEM_DEMO", "1")
    monkeypatch.setitem(sys.modules, "solem_workout_timer", timer)
    app = AppTest.from_file("app.py", default_timeout=30).run()
    assert not app.exception
    app.radio(key="solem_page").set_value("Treino").run()
    assert not app.exception
    app.selectbox(key="treino_exercicio").set_value(STAIRS).run()
    assert not app.exception
    return app


def test_old_timer_without_duration_helpers(monkeypatch):
    old = ModuleType("solem_workout_timer")

    def workout_timer(exercise, rest_seconds, can_apply, has_rest):
        if exercise == STAIRS:
            return {"id": "old-clock", "event": "use_time", "duration_seconds": 218}

    old.workout_timer = workout_timer
    app = open_stairs(monkeypatch, old)
    assert app.number_input(key=f"treino_duracao_min_{STAIRS}").value == 3
    assert app.number_input(key=f"treino_duracao_seg_{STAIRS}").value == 38


def test_missing_timer_allows_manual_entry(monkeypatch):
    app = open_stairs(monkeypatch, None)
    assert any("Temporizador indisponível" in w.value for w in app.warning)
    assert not app.number_input(key=f"treino_duracao_min_{STAIRS}").disabled
    assert not app.number_input(key=f"treino_duracao_seg_{STAIRS}").disabled
