import pytest
from streamlit.testing.v1 import AppTest
from solem_workout_timing import duration_seconds, duration_minutes, record_duration_seconds, apply_timing_event


def test_exact_duration_and_legacy_round_trip():
    assert duration_seconds(3, 38) == 218
    assert duration_minutes(218) == 4
    assert record_duration_seconds({"duracao_min": 4, "dados_extras": {"tempo_treino_segundos": 218}}) == 218
    assert record_duration_seconds({"duracao_min": 3}) == 180
    assert duration_seconds(0, 38) == 38
    for minutes, seconds in ((3, 60), (1440, 1), (-1, 0)):
        with pytest.raises(ValueError): duration_seconds(minutes, seconds)
    state = {}
    apply_timing_event(state, "Subida Escada (Andares)", ["duracao_min"],
                       {"id": "stairs-1", "event": "use_time", "duration_seconds": 218}, "timer")
    assert state["treino_duracao_min_Subida Escada (Andares)"] == 3
    assert state["treino_duracao_seg_Subida Escada (Andares)"] == 38


def test_stairs_save_edit_preserve_seconds_and_count(monkeypatch):
    monkeypatch.setenv("SOLEM_DEMO", "1")
    app = AppTest.from_file("app.py", default_timeout=30).run()
    app.radio(key="solem_page").set_value("Treino").run()
    app.selectbox(key="treino_exercicio").set_value("Subida Escada (Andares)").run()
    app.number_input(key="treino_repeticoes_Subida Escada (Andares)").set_value(14)
    app.number_input(key="treino_duracao_min_Subida Escada (Andares)").set_value(3)
    app.number_input(key="treino_duracao_seg_Subida Escada (Andares)").set_value(38)
    next(b for b in app.button if b.label == "Salvar treino").click().run()
    assert not app.exception
    saved = app.session_state["solem_demo_records"][-1]
    count = len(app.session_state["solem_demo_records"])
    assert saved["repeticoes"] == 14
    assert saved["dados_extras"]["tempo_treino_segundos"] == 218
    app.button(key=f"manage_edit_Treino_{saved['id']}").click().run()
    assert not app.exception
    assert [w for w in app.number_input if w.label == "Duração — minutos"][-1].value == 3
    seconds_field = [w for w in app.number_input if w.label == "Duração — segundos"][-1]
    assert seconds_field.value == 38
    seconds_field.set_value(39)
    next(b for b in app.button if "Salvar Alterações" in b.label).click().run()
    assert not app.exception
    updated = next(r for r in app.session_state["solem_demo_records"] if r["id"] == saved["id"])
    assert updated["dados_extras"]["tempo_treino_segundos"] == 219
    assert updated["repeticoes"] == 14
    assert len(app.session_state["solem_demo_records"]) == count
