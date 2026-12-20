# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

Dependencies are managed with uv only (`uv add <pkg>`, `uv add --dev <pkg>`); commit `uv.lock` with `pyproject.toml`.

```
uv run movie-info                                  # serve on http://127.0.0.1:5000 (PORT overrides the port)
uv run pytest                                      # all tests
uv run pytest tests/test_app.py::test_movie_page   # one test
uv run pytest -k not_found                         # tests matching a name
```

No linter or formatter is configured. The server does not reload: restart it after changing Python, the template or `.env`.

Running the app needs `OMDB_API_KEY` in `.env` (copy `.env.example`). The tests do not need it. The free key allows 1,000 requests a day and each search uses two or three.

## Architecture

A Flask app that renders on the server, with no JavaScript build step. The browser never talks to OMDb, so the key stays on the server.

- `omdb.py` is the only code that knows how OMDb responds. It returns a dict or a list, returns `None` when nothing matched, and raises `OmdbError(code)` when OMDb could not answer.
- `app.py` holds `create_app(client=None)`. Without a client it builds one from `.env`; tests pass their own.
- `templates/index.html` is the only page. It shows one of these states, depending on which variables it gets: `error`, `not_found`, `movie` (with optional `others`), or the home page.

A search (`/?q=`) calls `OmdbClient.find`, which picks the movie shown in full and returns the rest for the list below it:

1. Start from the exact title (`by_title`).
2. Take the first `search` result with the same name, ignoring case, punctuation and a leading The/A/An. It replaces the exact title only if it has at least `POPULARITY_FACTOR` (10) times its IMDb votes. The replaced movie stays in the list.
3. With no exact title, show that same-name result, or else the first search result.

This was chosen by comparing options on 33 real searches. Ignoring The/A alone shows "The Batman" for "batman", and taking the first search result shows "American Psycho" for "psycho". Any factor from 3 to 250 gave the same results.

An `OmdbError` code is used in three places that must agree: where `omdb.py` raises it, `ERROR_STATUS` in `app.py`, and the `{% if error == ... %}` branches in the template.

## OMDb behaviour the code depends on

- Failures usually arrive as HTTP 200 with `"Response": "False"` and an `Error` text, so check the body, not the status.
- HTTP 401 means either a bad key or a used-up daily limit. Only the `Error` text tells them apart.
- Title lookup (`t=`) prefers an exact title: "godfather" returns an obscure 2022 film, not "The Godfather" (1972). `find` exists to correct this.
- Search (`s=`) answers "Too many results." for very short titles such as "Up". The client treats this as no match, so such movies show without a list of others.
- Missing values are the string `"N/A"`. `_clean` removes those keys, so the template only checks whether a field exists.
- Only English titles are known. A Hebrew query that finds nothing gets its own hint.
- The key is part of the request URL, and httpx errors can contain that URL. Keep the `raise ... from None` in `_get`, and do not log httpx exceptions or requests.

## Hebrew interface

The page is `dir="rtl"` in Hebrew, while the movie data is in English. When adding text to the template:

- Wrap English values inside Hebrew text in `<bdi>`, and use `dir="auto"` on blocks that hold movie data.
- `dir="auto"` makes English blocks align left. Titles and ratings are aligned right again in `style.css`; the plot is left-aligned on purpose.
- `input:placeholder-shown { direction: rtl; }` is needed because an empty `dir="auto"` field counts as LTR and scrambles the Hebrew placeholder.

## Tests

The `browse(url, omdb, api_key=...)` fixture runs the whole app with a fake OMDb: `omdb` receives the request's query parameters and returns an `httpx.Response`. Use it for new cases so that no test reaches the network.
