from flask import make_response, render_template


def register_routes(app, title):
    @app.get("/")
    def index():
        return render_template("index.html", title=title())

    @app.get("/manifest.json")
    def manifest():
        response = make_response(
            render_template("manifest.json", title=title())
        )
        response.mimetype = "application/manifest+json"
        response.headers["Cache-Control"] = "no-cache"
        return response
