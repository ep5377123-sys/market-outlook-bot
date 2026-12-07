import requests


class FakeResponse:
    def __init__(self, status_code=200, payload=None, content=b"", headers=None):
        self.status_code = status_code
        self.payload = payload
        self.content = content
        self.headers = headers or {}

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(f"status {self.status_code}", response=self)


class FakeSession:
    def __init__(self, routes=None, post_responses=None):
        self.routes = routes or {}
        self.post_responses = list(post_responses or [])
        self.headers = {}
        self.gets = []
        self.posts = []

    def get(self, url, **kwargs):
        self.gets.append((url, kwargs))
        outcome = self.routes.get(url, FakeResponse(404))
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    def post(self, url, **kwargs):
        self.posts.append((url, kwargs))
        outcome = self.post_responses.pop(0) if self.post_responses else FakeResponse(204)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class FakeFred:
    def __init__(self, series):
        self.series = series
        self.calls = []

    def get_series(self, series_id, observation_start=None):
        self.calls.append((series_id, observation_start))
        outcome = self.series[series_id]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class FakeClassifier:
    def __init__(self, labels=None, error=None):
        self.labels = labels
        self.error = error
        self.calls = []

    def __call__(self, texts, **kwargs):
        self.calls.append((texts, kwargs))
        if self.error:
            raise self.error
        labels = self.labels or ["neutral"] * len(texts)
        return [{"label": label, "score": 0.9} for label in labels]
