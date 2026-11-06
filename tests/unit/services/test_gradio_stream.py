import json

import pytest
from src import gradio_app as ui


def mock_stream(monkeypatch, events):
    class Response:
        status_code = 200

        async def aiter_lines(self):
            for item in events:
                yield "data: " + (item if isinstance(item, str) else json.dumps(item))

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

    class Client:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            pass

        def stream(self, *args, **kwargs):
            return Response()

    monkeypatch.setattr(ui.httpx, "AsyncClient", lambda **kwargs: Client())


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "events,expected",
    [
        (
            [{"chunk": "Unverified [E"}, {"chunk": "99]."}, {"done": True, "answer": "Withheld", "invalid_citations": ["E99"]}],
            "Withheld",
        ),
        ([{"done": True, "answer": "Cached answer", "cache_hit": True}], "cached"),
        ([{"chunk": "Partial"}], "ended before completion"),
        (["{malformed"], "malformed response"),
        ([{"chunk": "Partial"}, {"error": "generation_failed"}], "No completed answer"),
    ],
)
async def test_ui_obeys_terminal_event(monkeypatch, events, expected):
    mock_stream(monkeypatch, events)
    output = [item async for item in ui.stream_response("question")]
    assert expected in output[-1]
    assert "Unverified" not in output[-1]


def test_citation_excerpt_is_escaped():
    text = ui.format_answer(
        "Answer",
        {
            "citations": [
                {"label": "E1", "excerpt": "<script>bad</script>", "title": "Paper", "source": "https://arxiv.org/pdf/1.pdf"}
            ]
        },
        True,
    )
    assert "<script>" not in text and "&lt;script&gt;" in text
    assert "not been independently reviewed" in text
