import sys
import types

import outlook
from fakes import FakeClassifier


def test_scores_map_to_sentiments_in_order():
    classifier = FakeClassifier(["positive", "negative", "neutral"])

    scores = outlook.score_texts(classifier, ["a", "b", "c"])

    assert [score.label for score in scores] == ["positive", "negative", "neutral"]
    assert scores[0].score == 0.9


def test_inputs_are_truncated_to_512_tokens():
    classifier = FakeClassifier()

    outlook.score_texts(classifier, ["a"])

    assert classifier.calls[0][1] == {"truncation": True, "max_length": 512}


def test_labels_are_lowercased():
    assert outlook.score_texts(FakeClassifier(["Positive"]), ["a"])[0].label == "positive"


def test_no_texts_skips_the_model():
    classifier = FakeClassifier()

    assert outlook.score_texts(classifier, []) == []
    assert classifier.calls == []


def test_missing_classifier_leaves_texts_unscored():
    assert outlook.score_texts(None, ["a", "b"]) == [None, None]


def test_scoring_failure_leaves_texts_unscored(caplog):
    scores = outlook.score_texts(FakeClassifier(error=RuntimeError("oom")), ["a", "b"])

    assert scores == [None, None]
    assert "FinBERT scoring failed" in caplog.text


def test_load_classifier_requests_finbert_on_cpu(monkeypatch):
    calls = []
    fake_transformers = types.SimpleNamespace(pipeline=lambda *args, **kwargs: calls.append((args, kwargs)) or "model")
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)

    assert outlook.load_classifier() == "model"
    assert calls == [(("text-classification",), {"model": "ProsusAI/finbert", "device": -1})]


def test_load_failure_returns_none(monkeypatch, caplog):
    def broken_pipeline(*args, **kwargs):
        raise OSError("no internet")

    monkeypatch.setitem(sys.modules, "transformers", types.SimpleNamespace(pipeline=broken_pipeline))

    assert outlook.load_classifier() is None
    assert "FinBERT failed to load" in caplog.text
