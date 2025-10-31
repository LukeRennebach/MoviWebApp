import os
import re

import requests
from flask import Flask, render_template, request, redirect, url_for, flash
from dotenv import load_dotenv

from data_manager import DataManager
from models import db, User, Movie

OMDB_URL = "https://www.omdbapi.com/"


def _extract_year(year_raw: str) -> int | None:
    """Extract a 4-digit year from a free-form OMDb year string.

    Examples:
        "1999–" -> 1999
        "1999/2000" -> 1999
        "N/A" -> None
    """
    if not year_raw:
        return None
    m = re.search(r"(\d{4})", year_raw)
    return int(m.group(1)) if m else None


app = Flask(__name__, instance_relative_config=True)
load_dotenv(os.path.join(app.instance_path, '.env'))

# Configuration
basedir = os.path.abspath(os.path.dirname(__file__))
app.config["SQLALCHEMY_DATABASE_URI"] = (
    f"sqlite:///{os.path.join(basedir, 'data/movies.db')}"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "temporary-secret-key-12345")

# Initialize DB and Data Manager
db.init_app(app)
data_manager = DataManager()


@app.route('/')
def index():
    """Render the home page with the list of users."""
    users = data_manager.get_users()
    return render_template('index.html', users=users)

@app.route('/users', methods=['GET'])
def list_users():
    """Return a simple stringified list of users (debug/utility)."""
    users = data_manager.get_users()
    return str(users)

@app.route('/users', methods=['POST'])
def add_user():
    """Add a new user to the database."""
    name = request.form.get('name', '').strip()
    if not name:
        flash('Please provide a user name.', 'error')
        return redirect(url_for('index'))
    try:
        data_manager.create_user(name)
        flash(f'User "{name}" created.', 'success')
    except ValueError as e:
        flash(str(e), 'error')
    except Exception as e:
        flash('Database error while creating user.', 'error')
    return redirect(url_for('index'))

@app.route('/users/<int:user_id>/delete', methods=['POST'])
def delete_user(user_id):
    """Delete a user and all their movies, then return to the home page"""
    user = User.query.get_or_404(user_id)
    try:
        # Delete all movies belonging to this user (safety if no cascade is set)
        for m in Movie.query.filter_by(user_id=user_id).all():
            db.session.delete(m)
        db.session.delete(user)
        db.session.commit()
        flash(f'User "{user.name}" deleted along with their movies.', 'success')
    except Exception as e:
        db.session.rollback()
        flash(f'Error deleting user: {str(e)}', 'error')
    return redirect(url_for('index'))


@app.route('/users/<int:user_id>/movies', methods=['GET'])
def user_movies(user_id):
    """Display all movies for a specific user."""
    user = User.query.get_or_404(user_id)
    movies = data_manager.get_movies(user_id)
    return render_template('movies.html', user=user, movies=movies)


@app.route('/users/<int:user_id>/movies', methods=['POST'])
def add_movie(user_id):
    """Add a new movie to user's favorite list via OMDb lookup with fallbacks."""
    User.query.get_or_404(user_id)
    name = (request.form.get('name') or '').strip()
    if not name:
        flash('Please provide a movie name.', 'error')
        return redirect(url_for('user_movies', user_id=user_id))

    api_key = os.getenv("OMDB_API_KEY")
    if not api_key:
        try:
            data_manager.add_movie(user_id, name, None, None, None)
            flash('OMDb key missing – added minimal movie with given title.', 'warning')
        except ValueError as e:
            flash(str(e), 'error')
        except Exception:
            flash('Database error while adding movie.', 'error')
        return redirect(url_for('user_movies', user_id=user_id))

    # Try OMDb lookup
    try:
        response = requests.get(
            OMDB_URL,
            params={"t": name, "apikey": api_key},
            timeout=10,
        )
        response.raise_for_status()
        data = response.json()
    except requests.RequestException:
        data = {"Response": "False", "Error": "Network error"}

    if data.get("Response") == "True":
        title = data.get("Title") or name
        director = data.get("Director") or None
        year = _extract_year(data.get("Year") or "")
        poster_url = data.get("Poster")
        if poster_url == "N/A":
            poster_url = None
        try:
            data_manager.add_movie(user_id, title, director, year, poster_url)
            flash(f'Movie "{title}" added successfully!', 'success')
        except ValueError as e:
            flash(str(e), 'error')
        except Exception:
            flash('Database error while adding movie.', 'error')
    else:
        # Fallback minimal add so the action still succeeds
        err = data.get("Error") or "Could not find movie in OMDb."
        try:
            data_manager.add_movie(user_id, name, None, None, None)
            flash(f'OMDb: {err} – added minimal movie with given title.', 'warning')
        except ValueError as e:
            flash(str(e), 'error')
        except Exception:
            flash('Database error while adding movie.', 'error')

    return redirect(url_for('user_movies', user_id=user_id))


@app.route('/users/<int:user_id>/movies/<int:movie_id>/update', methods=['POST'])
def update_movie(user_id, movie_id):
    """Update the title of a specific movie"""
    User.query.get_or_404(user_id)
    movie = Movie.query.get_or_404(movie_id)

    # Verify movie belongs to the user (assumes one-to-many User→Movie)
    if getattr(movie, 'user_id', None) != user_id:
        flash('Movie not found for this user', 'error')
        return redirect(url_for('user_movies', user_id=user_id))

    new_title = request.form.get('title')

    if new_title and new_title.strip():
        try:
            data_manager.update_movie(movie_id, new_title.strip())
            flash('Movie title updated successfully!', 'success')
        except ValueError as e:
            flash(str(e), 'error')
        except Exception:
            flash('Database error while updating movie.', 'error')
    else:
        flash('Please provide a valid movie title', 'error')

    return redirect(url_for('user_movies', user_id=user_id))


@app.route('/users/<int:user_id>/movies/<int:movie_id>/delete', methods=['POST'])
def delete_movie(user_id, movie_id):
    """Remove a specific movie from user's favorite list"""
    movie = Movie.query.get_or_404(movie_id)

    # Verify movie belongs to the user (assumes one-to-many User→Movie)
    if getattr(movie, 'user_id', None) != user_id:
        flash('Movie not found for this user', 'error')
        return redirect(url_for('user_movies', user_id=user_id))

    try:
        movie_name = movie.name
        data_manager.delete_movie(movie_id)
        flash(f'Movie "{movie_name}" deleted successfully!', 'success')
    except Exception:
        flash('Database error while deleting movie.', 'error')

    return redirect(url_for('user_movies', user_id=user_id))


@app.errorhandler(404)
def page_not_found(e):
    """404 handler."""
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_server_error(e):
    """500 handler."""
    return render_template('500.html'), 500


if __name__ == "__main__":
    with app.app_context():
        try:
            os.makedirs("data", exist_ok=True)
            db.create_all()
        except Exception:
            raise

    app.run(debug=True)