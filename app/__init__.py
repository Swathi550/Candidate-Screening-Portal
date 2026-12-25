import os
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask, jsonify, request

from .models import db, seed
from .routes import web

def create_app(config=None):
    load_dotenv(Path(__file__).parent.parent / ".env")
    default_db = "sqlite:////tmp/candidates.db" if os.getenv("VERCEL") else "sqlite:///candidates.db"
    app = Flask(__name__, template_folder="../templates", static_folder="../static")
    app.config.update(SECRET_KEY=os.getenv("SECRET_KEY"), ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD"),
                      SQLALCHEMY_DATABASE_URI=os.getenv("DATABASE_URL") or default_db,
                      SESSION_COOKIE_SAMESITE="Lax", SEND_FILE_MAX_AGE_DEFAULT=0, TEMPLATES_AUTO_RELOAD=True)
    app.config.update(config or {})
    if not app.config["SECRET_KEY"] or not app.config["ADMIN_PASSWORD"]:
        raise RuntimeError("SECRET_KEY and ADMIN_PASSWORD are required. Start the app with: python run.py")
    db.init_app(app)
    app.register_blueprint(web)

    @app.errorhandler(404)
    def handle_404(e):
        if request.path.startswith("/api/"):
            return jsonify(error="Session not found. Please start again."), 404
        return e

    @app.errorhandler(500)
    def handle_500(e):
        if request.path.startswith("/api/"):
            return jsonify(error="Internal server error. Please try again."), 500
        return e

    with app.app_context():
        db.create_all()
        seed()
    return app
