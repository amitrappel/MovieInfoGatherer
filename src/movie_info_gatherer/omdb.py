"""Small client for the OMDb API (https://www.omdbapi.com/)."""

import httpx

API_URL = "https://www.omdbapi.com/"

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


def _clean(data: dict) -> dict:
    """Drop the fields OMDb has no value for, which it marks as "N/A"."""
    return {key: value for key, value in data.items() if value not in ("N/A", "", None)}
