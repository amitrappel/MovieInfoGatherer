"""The app runs against a fake OMDb, so no key or network is needed."""

import httpx
import pytest

from movie_info_gatherer.app import create_app
from movie_info_gatherer.omdb import OmdbClient

BATMAN = {
    "Title": "Batman",
    "Year": "1989",
    "Plot": "The Dark Knight of Gotham City begins his war on crime.",
    "Director": "Tim Burton",
    "BoxOffice": "N/A",
    "Poster": "N/A",
    "Ratings": [{"Source": "Internet Movie Database", "Value": "7.5/10"}],
    "imdbID": "tt0096895",
    "Response": "True",
}
BEGINS = {"Title": "Batman Begins", "Year": "2005", "imdbID": "tt0372784", "Poster": "N/A"}


def error(message, status=200):
    return httpx.Response(status, json={"Response": "False", "Error": message})


@pytest.fixture
def browse():
    """Open `url` in an app whose OMDb answers each request with `omdb(params)`."""

    def _browse(url, omdb, api_key="test-key"):
        transport = httpx.MockTransport(lambda request: omdb(request.url.params))
        app = create_app(OmdbClient(api_key, transport=transport))
        return app.test_client().get(url)

    return _browse


def test_home_page_does_not_call_omdb(browse):
    response = browse("/", lambda params: pytest.fail("unexpected OMDb request"))
    assert response.status_code == 200


def test_search_shows_best_match_and_the_other_movies(browse):
    def omdb(params):
        assert params["apikey"] == "test-key"
        if "t" in params:
            return httpx.Response(200, json=BATMAN)
        return httpx.Response(200, json={"Response": "True", "Search": [BATMAN, BEGINS]})

    response = browse("/?q=batman", omdb)
    assert response.status_code == 200
    assert "Tim Burton" in response.text
    assert "7.5/10" in response.text
    assert "/movie/tt0372784" in response.text
    assert "/movie/tt0096895" not in response.text  # already shown as the best match
    assert "N/A" not in response.text


def test_short_title_works_when_search_has_too_many_results(browse):
    def omdb(params):
        return httpx.Response(200, json=BATMAN) if "t" in params else error("Too many results.")

    response = browse("/?q=up", omdb)
    assert response.status_code == 200
    assert "Tim Burton" in response.text


def test_partial_title_falls_back_to_first_search_result(browse):
    def omdb(params):
        if "t" in params:
            return error("Movie not found!")
        if "s" in params:
            return httpx.Response(200, json={"Response": "True", "Search": [BEGINS]})
        assert params["i"] == "tt0372784"
        return httpx.Response(200, json={**BEGINS, "Director": "Nolan", "Response": "True"})

    assert "Nolan" in browse("/?q=batman+beg", omdb).text


@pytest.mark.parametrize(
    ("exact_votes", "popular_votes", "shown"),
    [
        ("8,250", "2,262,742", "popular"),
        ("N/A", "2,262,742", "popular"),
        ("100", "1,000", "popular"),
        ("100", "999", "exact"),
        ("N/A", "N/A", "exact"),
    ],
)
@pytest.mark.parametrize("exact_in_search", [True, False])
def test_much_more_popular_namesake_is_shown_first(
    browse, exact_votes, popular_votes, shown, exact_in_search
):
    exact = {"Title": "Godfather", "imdbID": "tt13130308", "imdbVotes": exact_votes}
    popular = {"Title": "The Godfather", "imdbID": "tt0068646", "imdbVotes": popular_votes}
    sequel = {"Title": "The Godfather Part II", "imdbID": "tt0071562"}

    def omdb(params):
        if "t" in params:
            return httpx.Response(200, json={**exact, "Response": "True"})
        if "s" in params:
            found = [sequel, popular] + ([exact] if exact_in_search else [])
            return httpx.Response(200, json={"Response": "True", "Search": found})
        assert params["i"] == popular["imdbID"]
        return httpx.Response(200, json={**popular, "Response": "True"})

    page = browse("/?q=godfather", omdb).text
    main, other = (popular, exact) if shown == "popular" else (exact, popular)
    assert f'<h1 dir="auto">{main["Title"]}</h1>' in page
    assert f"/movie/{main['imdbID']}" not in page
    assert page.count(f"/movie/{other['imdbID']}") == 1  # still reachable, listed once


def test_movie_page(browse):
    def omdb(params):
        assert params["i"] == "tt0096895"
        return httpx.Response(200, json=BATMAN)

    assert "Tim Burton" in browse("/movie/tt0096895", omdb).text


def test_malformed_movie_id_is_rejected(browse):
    response = browse("/movie/nope", lambda params: pytest.fail("unexpected OMDb request"))
    assert response.status_code == 404


@pytest.mark.parametrize(
    ("query", "hint"), [("zzzz", "האיות"), ("התחלה", "באנגלית בלבד")]
)
def test_not_found(browse, query, hint):
    response = browse(f"/?q={query}", lambda params: error("Movie not found!"))
    assert response.status_code == 404
    assert hint in response.text


@pytest.mark.parametrize(
    ("answer", "status", "text"),
    [
        (error("Invalid API key!", 401), 503, "לא התקבל"),
        (error("Request limit reached!", 401), 503, "מכסת הבקשות"),
        (httpx.Response(502, text="<html>Bad gateway</html>"), 502, "לא הצלחנו"),
    ],
)
def test_omdb_errors_are_explained(browse, answer, status, text):
    response = browse("/?q=batman", lambda params: answer)
    assert response.status_code == status
    assert text in response.text
    assert "test-key" not in response.text


def test_network_failure_is_explained(browse):
    def omdb(params):
        raise httpx.ConnectError("no network")

    assert browse("/?q=batman", omdb).status_code == 502


def test_missing_key_shows_setup_steps(browse):
    response = browse(
        "/?q=batman", lambda params: pytest.fail("unexpected OMDb request"), api_key=""
    )
    assert response.status_code == 503
    assert "apikey.aspx" in response.text


def test_text_from_omdb_is_escaped(browse):
    movie = {**BATMAN, "Title": "<script>alert(1)</script>"}

    def omdb(params):
        return httpx.Response(200, json=movie) if "t" in params else error("Movie not found!")

    assert "<script>" not in browse("/?q=x", omdb).text
