"""Entry point: `python wsgi.py` for dev, `gunicorn wsgi:app` for production."""
from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(debug=True)
