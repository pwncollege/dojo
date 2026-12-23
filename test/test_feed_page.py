import pathlib
import re

import pytest
from jinja2 import ChoiceLoader, DictLoader, Environment, FileSystemLoader


@pytest.mark.parametrize("event_type, event_data", [
    ("container_start", {"mode": "assessment"}),
    ("challenge_solve", {"points": 1, "first_blood": False}),
])
def test_initial_feed_events_link_to_challenge_path(event_type, event_data):
    templates = pathlib.Path(__file__).resolve().parents[1] / "site/theme/templates"
    env = Environment(autoescape=True, loader=ChoiceLoader([
        DictLoader({"base.html": "{% block content %}{% endblock %}"}),
        FileSystemLoader(templates),
    ]))
    env.globals["url_for"] = lambda endpoint, **values: f"/{endpoint}"
    event = {
        "id": "event-id",
        "type": event_type,
        "timestamp": "2025-01-01T00:00:00+00:00",
        "user_id": 1,
        "user_name": "hacker",
        "user_belt": None,
        "user_emojis": [],
        "data": {
            "challenge_id": "apple",
            "challenge_name": "Apple",
            "module_id": "hello",
            "module_name": "Hello",
            "dojo_id": "example",
            "dojo_name": "Example",
        } | event_data,
    }

    page = env.get_template("feed.html").render(initial_events=[event])

    assert re.findall(r'<a href="([^"]*)"><strong>Apple</strong></a>', page) == ["/example/hello/apple"]
