"""Web interface: type a movie name, see its details."""

import os
import re

from dotenv import find_dotenv, load_dotenv
from flask import Flask, abort, render_template, request

from .omdb import OmdbClient, OmdbError

ERROR_STATUS = {
    "missing_key": 503,
    "invalid_key": 503,
    "limit_reached": 503,
    "unavailable": 502,
}


def create_app(client: OmdbClient | None = None) -> Flask:
    app = Flask(__name__)
    if client is None:
        load_dotenv(find_dotenv(usecwd=True))
        client = OmdbClient(os.environ.get("OMDB_API_KEY", "").strip())

    @app.get("/")
    def home():
        query = request.args.get("q", "").strip()
        if not query:
            return render_template("index.html")

        movie = client.by_title(query)
        others = client.search(query)
        if movie is None and others:
            movie = client.by_id(others[0]["imdbID"])
        if movie is None:
            hebrew = re.search(r"[\u0590-\u05ff]", query) is not None
            return render_template("index.html", query=query, not_found=True, hebrew=hebrew), 404

        others = [other for other in others if other["imdbID"] != movie["imdbID"]]
        return render_template("index.html", query=query, movie=movie, others=others)

    @app.get("/movie/<imdb_id>")
    def movie_page(imdb_id: str):
        if not re.fullmatch(r"tt\d{7,10}", imdb_id):
            abort(404)
        movie = client.by_id(imdb_id)
        if movie is None:
            return render_template("index.html", not_found=True), 404
        return render_template("index.html", movie=movie)

    @app.errorhandler(OmdbError)
    def omdb_failed(error: OmdbError):
        query = request.args.get("q", "").strip()
        page = render_template("index.html", query=query, error=error.code)
        return page, ERROR_STATUS[error.code]

    return app


def main() -> None:
    create_app().run(host="127.0.0.1", port=int(os.environ.get("PORT", "5000")))
