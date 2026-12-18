"""Optional Streamlit interaction tests. Run from the repository root."""

import pytest

AppTest = pytest.importorskip("streamlit.testing.v1").AppTest


@pytest.mark.parametrize("policy, answer, expected", [
    ("Express delivery takes 48 hours.", "Express delivery takes 2 days.", ["SUPPORTED"]),
    ("Members cannot cancel bookings.", "Members can cancel bookings.", ["CONTRADICTED"]),
    ("Pickup is free only if prepaid.", "Pickup is free.", ["UNSUPPORTED"]),
    ("Setup costs $1,500.", "Setup costs $1500. Saturn has rings.", ["SUPPORTED", "OFF_TOPIC"]),
    ("Delivery is free.", "Is delivery free?", []),
])
def test_custom(policy, answer, expected):
    app = AppTest.from_file("app.py", default_timeout=10).run()
    app.radio[0].set_value("Custom").run()
    app.text_area[0].input(policy)
    app.text_area[1].input(answer)
    app.button[0].click().run()
    assert not app.exception and not app.error
    report = app.session_state["result"][1]
    assert [c["verdict"] for c in report["claims"]] == expected
    if expected:
        assert app.metric[0].value == f'{report["groundedness_score"]:.0%}'
    else:
        assert "No claims" in app.info[0].value
    app.text_area[1].input("").run()
    assert not app.metric and "changed" in app.info[0].value
    app.button[0].click().run()
    assert "Answer" in app.error[0].value
