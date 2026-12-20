"""Small client for the OMDb API (https://www.omdbapi.com/)."""

import re

import httpx

API_URL = "https://www.omdbapi.com/"

# How many times more IMDb votes a movie needs to be shown instead of the one whose
# title is exactly what was typed. High enough to keep "Batman" over "The Batman" (x2),
# low enough to prefer "The Godfather" to an obscure "Godfather" (x274).
POPULARITY_FACTOR = 10

# OMDb reports "nothing matched" as an error; these are not failures for us.
# "Too many results." is what a search for a very short title ("Up", "It") returns.
_NO_MATCH = {
    "Movie not found!",
    "Too many results.",
    "Incorrect IMDb ID.",
    "Error getting data.",
}


class OmdbError(Exception):
    """OMDb could not answer. `code` says why:

    missing_key, invalid_key, limit_reached or unavailable.
    """

    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


class OmdbClient:
    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None):
        self._api_key = api_key
        self._http = httpx.Client(timeout=10, transport=transport)

    def find(self, title: str) -> tuple[dict | None, list[dict]]:
        """The movie `title` most likely means, in full, and the other movies found.

        OMDb's title lookup insists on the exact title, so "godfather" gives an obscure
        "Godfather". A much more popular movie that differs only by The/A/An wins.
        """
        movie = self.by_title(title)
        others = self.search(title)
        namesake = next((m for m in others if _name(m["Title"]) == _name(title)), None)

        if movie is None:
            if others:
                movie = self.by_id((namesake or others[0])["imdbID"])
        elif namesake and namesake["imdbID"] != movie["imdbID"]:
            popular = self.by_id(namesake["imdbID"])
            if popular and _votes(popular) >= POPULARITY_FACTOR * max(_votes(movie), 1):
                if all(other["imdbID"] != movie["imdbID"] for other in others):
                    others.insert(0, movie)  # keep the exact title within reach
                movie = popular

        if movie:
            others = [other for other in others if other["imdbID"] != movie["imdbID"]]
        return movie, others

    def by_title(self, title: str) -> dict | None:
        """Full details of the movie OMDb considers the best match for `title`."""
        return self._movie(t=title, type="movie")

    def by_id(self, imdb_id: str) -> dict | None:
        """Full details of the movie with this IMDb ID."""
        return self._movie(i=imdb_id)

    def search(self, title: str) -> list[dict]:
        """Up to 10 movies whose title contains `title` (Title, Year, imdbID, Poster)."""
        data = self._get(s=title, type="movie")
        return [_clean(item) for item in data["Search"]] if data else []

    def _movie(self, **params: str) -> dict | None:
        data = self._get(plot="full", **params)
        return _clean(data) if data else None

    def _get(self, **params: str) -> dict | None:
        if not self._api_key:
            raise OmdbError("missing_key")
        try:
            response = self._http.get(API_URL, params={"apikey": self._api_key, **params})
            data = response.json()
        except (httpx.HTTPError, ValueError):
            # "from None": the original error can carry the URL, which holds the key.
            raise OmdbError("unavailable") from None

        if data.get("Response") == "True":
            return data
        error = data.get("Error", "")
        if error in _NO_MATCH:
            return None
        if response.status_code == 401:
            raise OmdbError("limit_reached" if "limit" in error.lower() else "invalid_key")
        raise OmdbError("unavailable")


def _name(title: str) -> str:
    """The title without case, punctuation or a leading The/A/An, for comparing."""
    title = re.sub(r"^(the|a|an)\s+", "", title.strip().casefold())
    return re.sub(r"\W+", " ", title).strip()


def _votes(movie: dict) -> int:
    return int(movie.get("imdbVotes", "0").replace(",", ""))


def _clean(data: dict) -> dict:
    """Drop the fields OMDb has no value for, which it marks as "N/A"."""
    return {key: value for key, value in data.items() if value not in ("N/A", "", None)}
