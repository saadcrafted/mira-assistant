from mira.tools import search, weather


# ---------- weather ----------

def test_parse_nowcast():
    text = weather.parse_nowcast({"nowcast": {"temp": 18, "feelsLike": 17, "relHum": 60}})
    assert "18°C" in text and "60%" in text


def test_parse_nowcast_missing_data():
    assert weather.parse_nowcast({}) is None
    assert weather.parse_nowcast({"nowcast": {}}) is None
    assert weather.parse_nowcast({"nowcast": {"temp": 1}}) is None
    assert weather.parse_nowcast("garbage") is None


def test_weather_happy_path(monkeypatch):
    monkeypatch.setenv("WEATHER_API_KEY", "test")

    def fake_get(url, params=None, headers=None):
        if "nominatim" in url:
            return [{"lat": "31.5", "lon": "74.3"}]
        assert "31.5,74.3" in url
        return {"nowcast": {"temp": 20, "feelsLike": 19, "relHum": 50}}

    monkeypatch.setattr(weather, "_http_get_json", fake_get)
    result = weather.get_current_weather("Lahore")

    assert result.startswith("Weather in Lahore")
    assert "20°C" in result


def test_weather_city_not_found(monkeypatch):
    monkeypatch.setattr(weather, "_http_get_json", lambda *a, **k: [])
    assert "couldn't find" in weather.get_current_weather("Nowhereville")


def test_weather_unavailable(monkeypatch):
    monkeypatch.setenv("WEATHER_API_KEY", "test")

    def fake_get(url, params=None, headers=None):
        return [{"lat": "1", "lon": "2"}] if "nominatim" in url else {}

    monkeypatch.setattr(weather, "_http_get_json", fake_get)
    assert "unavailable" in weather.get_current_weather("Lahore")


def test_weather_empty_city():
    assert weather.get_current_weather("  ").startswith("Error")


# ---------- search ----------

class FakeTavily:
    def __init__(self, response):
        self.response = response
        self.queries = []

    def search(self, **kwargs):
        self.queries.append(kwargs)
        return self.response


def test_format_results():
    text = search.format_results(
        {"answer": "42", "results": [{"title": "T", "url": "http://x", "content": "C"}]}
    )
    assert "Summary: 42" in text and "http://x" in text


def test_format_results_nothing():
    assert search.format_results({"results": [], "answer": None}) is None
    assert search.format_results({}) is None


def test_search_result_is_untrusted(monkeypatch):
    fake = FakeTavily({"answer": "a", "results": [{"title": "T", "url": "u", "content": "c"}]})
    monkeypatch.setattr(search, "_client", lambda: fake)

    result = search.web_search("python")

    assert result.startswith("<<<UNTRUSTED WEB SEARCH START>>>")
    assert fake.queries[0]["query"] == "python"


def test_search_no_results_does_not_crash(monkeypatch):
    monkeypatch.setattr(search, "_client", lambda: FakeTavily({"results": [], "answer": None}))
    assert search.web_search("zzzz") == "No results found."


def test_search_empty_query():
    assert search.web_search("").startswith("Error")
