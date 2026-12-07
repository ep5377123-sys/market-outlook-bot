import pytest
import requests

import outlook
from fakes import FakeResponse, FakeSession


def test_short_text_is_one_chunk():
    assert outlook.split_message("a\nb", 2000) == ["a\nb"]


def test_split_on_line_boundaries_within_limit():
    lines = [f"line {index:03d} " + "x" * 90 for index in range(60)]

    chunks = outlook.split_message("\n".join(lines), 2000)

    assert len(chunks) > 1
    assert all(len(chunk) <= 2000 for chunk in chunks)
    assert "\n".join(chunks).split("\n") == lines


def test_line_longer_than_limit_is_cut():
    chunks = outlook.split_message("y" * 4500, 2000)

    assert [len(chunk) for chunk in chunks] == [2000, 2000, 500]


def test_exact_limit_fits_in_one_chunk():
    assert outlook.split_message("z" * 2000, 2000) == ["z" * 2000]


def test_blank_lines_are_kept_inside_chunks():
    assert outlook.split_message("a\n\nb", 2000) == ["a\n\nb"]


def test_no_whitespace_only_chunk_is_produced():
    text = "a" * 1999 + "\n\n\n" + "b"

    chunks = outlook.split_message(text, 2000)

    assert all(chunk.strip() for chunk in chunks)
    assert all(len(chunk) <= 2000 for chunk in chunks)


def test_empty_text_has_no_chunks():
    assert outlook.split_message("", 2000) == []


def test_each_chunk_is_posted_in_order_without_mentions():
    session = FakeSession()

    outlook.post_to_discord(session, "https://hook", ["one", "two"])

    assert [post[1]["json"]["content"] for post in session.posts] == ["one", "two"]
    assert session.posts[0][1]["json"]["allowed_mentions"] == {"parse": []}
    assert session.posts[0][0] == "https://hook"


def test_rate_limited_chunk_waits_and_retries(no_sleep):
    session = FakeSession(post_responses=[FakeResponse(429, headers={"Retry-After": "0.5"}), FakeResponse(204)])

    outlook.post_to_discord(session, "https://hook", ["one"])

    assert len(session.posts) == 2
    assert no_sleep == [0.5]


def test_persistent_rate_limit_raises_without_final_wait(no_sleep):
    session = FakeSession(post_responses=[FakeResponse(429, headers={"Retry-After": "2"})] * 3)

    with pytest.raises(requests.HTTPError):
        outlook.post_to_discord(session, "https://hook", ["one"])
    assert len(session.posts) == 3
    assert no_sleep == [2.0, 2.0]


def test_rejected_webhook_raises():
    session = FakeSession(post_responses=[FakeResponse(404)])

    with pytest.raises(requests.HTTPError):
        outlook.post_to_discord(session, "https://hook", ["one", "two"])
    assert len(session.posts) == 1


def test_http_status_of_error_without_response():
    assert outlook.http_status(requests.ConnectionError("down")) == "ConnectionError"
    assert outlook.http_status(requests.HTTPError(response=FakeResponse(401))) == 401
