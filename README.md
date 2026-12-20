# MovieInfoGatherer

A small web app: type a movie name and get its plot, ratings, cast, awards and more, using the free [OMDb API](https://www.omdbapi.com/). The interface is in Hebrew.

If several movies share the name, the best match is shown first and the others are listed below it. OMDb only knows English titles, so search for "Inception" and not "התחלה".

## Setup

You need [uv](https://docs.astral.sh/uv/getting-started/installation/) and a free OMDb key.

1. Get a key at [omdbapi.com/apikey.aspx](https://www.omdbapi.com/apikey.aspx), then click the activation link in the email you receive.
2. Clone the project:

   ```
   git clone https://github.com/amitrappel/MovieInfoGatherer.git
   cd MovieInfoGatherer
   ```

3. Copy `.env.example` to `.env` and paste your key after `OMDB_API_KEY=`. Git ignores `.env`, so the key stays on your computer.

## Run

```
uv run movie-info
```

Open <http://127.0.0.1:5000>. To use another port, set the `PORT` environment variable.

The free key allows 1,000 requests a day. Each search uses two or three.

## Tests

```
uv run pytest
```

The tests use a fake OMDb, so they need no key.
