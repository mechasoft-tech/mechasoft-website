"""Mechasoft marketing site: Flask application factory."""
from flask import Flask
from flask_wtf import CSRFProtect

from .config import Config

csrf = CSRFProtect()


def create_app(config_object: type = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)
    csrf.init_app(app)

    from .routes import bp

    from .unsubscribe import bp as unsubscribe_bp

    app.register_blueprint(bp)
    app.register_blueprint(unsubscribe_bp)
    return app
