"""Dedicated process entry point for scheduled publication jobs."""

from app import create_app
from app.scheduler import run_forever


def main():
    app = create_app()
    with app.app_context():
        run_forever()


if __name__ == "__main__":
    main()
