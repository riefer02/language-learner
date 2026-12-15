"""Navigation and IA regressions: header lookup, nav groups, course stepper."""

from app import db
from app.languages.seed import seed_amharic
from app.learning.hangul_data import HANGUL_LESSONS
from app.learning.service import get_or_create_local_user
from app.models_language import Language


def test_header_lookup_and_sidebar_nav(client):
    client.get("/ko/learn")
    page = client.get("/ko/learn")

    assert b'class="nav-lookup"' in page.data
    assert b'name="q"' in page.data
    assert b'action="/ko/translate"' in page.data
    assert b'id="nav-learn-label">Learn</p>' in page.data
    assert b'id="nav-practice-label">Practice</p>' in page.data
    assert b'id="nav-words-label">Words</p>' in page.data
    assert b'id="primary-nav"' in page.data
    assert b"Look up" in page.data
    assert b"Hangul" in page.data
    assert b"Resources" not in page.data


def test_look_up_prefills_query(client):
    client.get("/ko/learn")

    page = client.get("/ko/translate?q=thank%20you")

    assert page.status_code == 200
    assert b'value="thank you"' in page.data
    assert b"Look up a word or phrase" in page.data


def test_hangul_lesson_has_clickable_stepper(client):
    client.get("/ko/learn")
    lesson = HANGUL_LESSONS[1]

    page = client.get(f"/ko/learn/hangul/{lesson['slug']}")

    assert page.status_code == 200
    assert b"course-stepper" in page.data
    assert b'aria-current="step"' in page.data
    assert HANGUL_LESSONS[0]["slug"].encode() in page.data
    assert b'id="hangul-bar"' in page.data


def test_lookup_opens_on_the_interface_with_help_hidden(client):
    client.get("/ko/learn")
    page = client.get("/ko/translate")
    html = page.get_data(as_text=True)

    assert page.status_code == 200
    assert (
        '<details class="page-help" data-first-visit="kiku-help-lookup">'
        in html
    )
    assert "tutorial-card" not in html
    assert "How this works" in html
    assert html.index('id="english-text"') > html.index('class="page-help"')


def test_teacher_and_find_words_use_first_visit_help(client):
    client.get("/ko/learn")

    teacher = client.get("/ko/learn/teacher")
    assert teacher.status_code == 200
    assert b'data-first-visit="kiku-help-teacher"' in teacher.data

    find_words = client.get("/ko/library?tab=find")
    assert find_words.status_code == 200
    assert b'data-first-visit="kiku-help-dictionary"' in find_words.data


def test_amharic_nav_hides_practice_and_moves_fidel_to_learn(client, app):
    client.get("/ko/learn")
    with app.app_context():
        seed_amharic()
        user = get_or_create_local_user()
        amharic = Language.query.filter_by(code="am").one()
        user.target_language_id = amharic.id
        db.session.commit()

    page = client.get("/am/learn")
    if page.status_code == 302:
        page = client.get(page.headers["Location"])

    # Amharic has the spoken teacher but not the Korean-only scenes or gym.
    learn = page.data.split(b'id="nav-learn-label"', 1)[1].split(
        b'id="nav-practice-label"', 1
    )[0]
    practice = page.data.split(b'id="nav-practice-label"', 1)[1].split(
        b'id="nav-words-label"', 1
    )[0]
    assert b"Teacher" in practice
    assert b"Scenes" not in practice
    assert b"Sound Gym" not in practice
    assert b"Fidel" in learn

    fidel = client.get("/am/learn/fidel/fidel-1")
    assert fidel.status_code == 200
    assert b"course-stepper" in fidel.data


def test_sidebar_marks_the_current_page(client):
    client.get("/ko/learn")
    html = client.get("/ko/learn").data.decode()
    nav = html.split('id="primary-nav"', 1)[1].split("</nav>", 1)[0]

    today = nav.split('href="/ko/learn/"', 1)[1].split("</a>", 1)[0]
    assert 'aria-current="page"' in today
    reviews = nav.split('href="/ko/learn/review', 1)[1].split("</a>", 1)[0]
    assert 'aria-current="page"' not in reviews


def test_lookup_empty_hint_tracks_the_result(client, app):
    from app.models import Phrase

    client.get("/ko/learn")
    blank = client.get("/ko/translate").data.decode()
    blank_panel = blank.split('id="lookup-empty"', 1)[1].split(">", 1)[0]
    assert "hidden" not in blank_panel

    with app.app_context():
        language = Language.query.filter_by(code="ko").one()
        phrase = Phrase(
            source_text="good morning",
            target_text="좋은 아침이에요",
            target_language_id=language.id,
            audio_path="/static/audio/good_morning.mp3",
        )
        db.session.add(phrase)
        db.session.commit()
        phrase_uuid = phrase.uuid

    filled = client.get(f"/ko/translate?phrase={phrase_uuid}").data.decode()
    filled_panel = filled.split('id="lookup-empty"', 1)[1].split(">", 1)[0]
    assert "hidden" in filled_panel
