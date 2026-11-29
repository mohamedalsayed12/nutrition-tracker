"""Regression tests for bugs fixed in the resumed code review."""
import re
from datetime import datetime
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import services.voice_log as voice_log
from database import db
from models import FoodLog, SavedEatingDay, User
from services.voice_parser import parse_meal_text


BAHRAIN = ZoneInfo("Asia/Bahrain")  # UTC+3, no daylight saving


def _csrf(page):
    match = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', page.decode())
    return match.group(1)


def _classic_sign_in(client):
    client.post("/classic/register", data={
        "csrf_token": _csrf(client.get("/classic/register").data), "name": "Page User",
        "email": "page@example.com", "password": "a-secure-password",
    })
    client.post("/classic/login", data={
        "csrf_token": _csrf(client.get("/classic/login").data),
        "email": "page@example.com", "password": "a-secure-password",
    })
    return db.session.query(User).filter_by(email="page@example.com").one().uid


def _session_token(client, name):
    with client.session_transaction() as session:
        session[name] = "expected-token"


# --- Auth: the classic pages' form token check ---------------------------------

def test_non_ascii_form_token_is_rejected_not_a_server_error(app, client):
    """secrets.compare_digest raises TypeError for non-ASCII str, which was a 500."""
    with app.app_context():
        _classic_sign_in(client)
    _session_token(client, "_save_day_token")
    response = client.post("/classic/days/save", data={"_save_day_token": "tökén", "day": "2026-10-20"})
    assert response.status_code == 400


def test_wrong_form_token_is_rejected(app, client):
    with app.app_context():
        _classic_sign_in(client)
    _session_token(client, "_save_day_token")
    response = client.post("/classic/days/save", data={"_save_day_token": "wrong", "day": "2026-10-20"})
    assert response.status_code == 400


# --- Timezone: a day saved on the classic pages records its timezone ------------

def test_classic_saved_day_records_timezone_so_api_edits_unsave_it(app, client):
    with app.app_context():
        user_id = _classic_sign_in(client)
        # 01:00 on 20 October in Bahrain is 22:00 on 19 October in UTC.
        log = FoodLog(user_id=user_id, meal="snack", fdc_id=1, food_name="Dates", grams=50, nutrients=[],
                      logged_at=datetime(2026, 10, 20, 1, 0, tzinfo=BAHRAIN))
        db.session.add(log)
        db.session.commit()
        log_id = log.id
    client.set_cookie("tracker_timezone", "Asia/Bahrain")
    _session_token(client, "_save_day_token")
    saved = client.post("/classic/days/save", data={"_save_day_token": "expected-token", "day": "2026-10-20"})
    assert saved.status_code == 302
    with app.app_context():
        day = db.session.query(SavedEatingDay).one()
        assert day.timezone == "Asia/Bahrain"
        # Editing the food through the service layer must reopen that local day.
        from services.logs import invalidate_day
        invalidate_day(db.session.get(FoodLog, log_id))
        db.session.commit()
        assert db.session.query(SavedEatingDay).count() == 0


# --- Auth: exercise search spends the app's API Ninjas key ---------------------

def test_exercise_search_requires_sign_in(client, authorized_headers, monkeypatch):
    monkeypatch.setattr("routers.foods.search_exercises", lambda query: ["Push-ups"])
    assert client.get("/api/v1/exercises", query_string={"q": "push"}).status_code == 401
    signed_in = client.get("/api/v1/exercises", headers=authorized_headers, query_string={"q": "push"})
    assert signed_in.status_code == 200
    assert signed_in.json == {"exercises": ["Push-ups"]}


# --- Units: spoken millilitres converted through a non-1-cup portion ------------

def _portion(description, grams):
    return SimpleNamespace(portion_description=description, gram_weight=grams, amount=1,
                           modifier=None, measure_unit=None)


def test_spoken_ml_uses_the_cup_portions_real_volume():
    # The only cup portion is half a cup, chopped (so it is not used as a
    # volume reference). 250 ml is 250 / 118.29 half-cups = 2.11 x 80 g.
    food = SimpleNamespace(fdc_id=5, description="Mango, raw", data_type="SR Legacy", brand_name=None,
                           gtin_upc=None, nutrients=[], serving_size=None, serving_size_unit=None,
                           household_serving_fulltext=None,
                           food_portions=[_portion("0.5 cup, chopped", 80)])
    grams, label = voice_log._grams(food, parse_meal_text("250 ml of mango")[1][0])
    assert round(grams, 1) == 169.1  # was 84.5 g: the half-cup weight treated as a full cup
    assert label == "250 ml"


def test_spoken_ml_with_a_one_cup_portion_is_unchanged():
    food = SimpleNamespace(fdc_id=6, description="Mango, raw", data_type="SR Legacy", brand_name=None,
                           gtin_upc=None, nutrients=[], serving_size=None, serving_size_unit=None,
                           household_serving_fulltext=None,
                           food_portions=[_portion("1 cup, chopped", 165)])
    grams, _label = voice_log._grams(food, parse_meal_text("250 ml of mango")[1][0])
    assert round(grams, 1) == round(250 * 165 / 236.5882365, 1)
