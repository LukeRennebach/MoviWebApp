from typing import List, Optional

from sqlalchemy.exc import SQLAlchemyError

from models import db, User, Movie


class DataManager:
    """Database operations for users and movies.

    This layer performs basic input validation, normalizes strings, and wraps
    database commits with rollback-on-error to keep the session consistent.
    It raises ValueError for invalid inputs and re-raises SQLAlchemyError for
    database failures (so callers can decide how to handle them).
    """

    # ----------------------
    # Utility / Normalization
    # ----------------------
    @staticmethod
    def _clean_str(value: Optional[str]) -> Optional[str]:
        """Return a stripped string or None if empty/None.

        Args:
            value: The raw input string.

        Returns:
            A stripped string or None if the input is falsy/empty after
            stripping.
        """
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned if cleaned else None

    @staticmethod
    def _ensure_len(value: Optional[str], max_len: int, field: str) -> None:
        """Ensure a string does not exceed a maximum length.

        Args:
            value: The (already cleaned) string value.
            max_len: The maximum allowed length.
            field: The field name for error messages.

        Raises:
            ValueError: If the value is longer than ``max_len``.
        """
        if value is not None and len(value) > max_len:
            raise ValueError(f"{field} must be ≤ {max_len} characters.")

    # -------- Users --------
    def create_user(self, name: str) -> User:
        """Create a new user.

        Args:
            name: Display name (required, max 100 chars).

        Returns:
            The persisted :class:`User` instance.

        Raises:
            ValueError: If ``name`` is empty or exceeds limits.
            SQLAlchemyError: On database failure.
        """
        cleaned = self._clean_str(name)
        if not cleaned:
            raise ValueError("User name cannot be empty.")
        self._ensure_len(cleaned, 100, "User name")

        user = User(name=cleaned)
        try:
            db.session.add(user)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            raise
        return user

    def get_users(self) -> List[User]:
        """Return all users (unsorted)."""
        return User.query.all()

    # -------- Movies --------
    def get_movies(self, user_id: int) -> List[Movie]:
        """Return all movies for a given user.

        Args:
            user_id: The owning user's id (must be positive).

        Returns:
            A list of :class:`Movie` objects (possibly empty).

        Raises:
            ValueError: If ``user_id`` is not positive.
        """
        if not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("user_id must be a positive integer.")
        return Movie.query.filter_by(user_id=user_id).all()

    def add_movie(
        self,
        user_id: int,
        name: str,
        director: Optional[str],
        year: Optional[int],
        poster_url: Optional[str],
    ) -> Movie:
        """Create a movie for a user.

        Args:
            user_id: Owner user id (must exist and be positive).
            name: Movie title (required, max 200 chars).
            director: Optional director (max 100 chars).
            year: Optional release year in [1888, 2100].
            poster_url: Optional poster URL/path (max 500 chars).

        Returns:
            The persisted :class:`Movie` instance.

        Raises:
            ValueError: If inputs are invalid.
            SQLAlchemyError: On database failure.
        """
        if not isinstance(user_id, int) or user_id <= 0:
            raise ValueError("user_id must be a positive integer.")

        title = self._clean_str(name)
        if not title:
            raise ValueError("Movie title cannot be empty.")
        self._ensure_len(title, 200, "Movie title")

        director_clean = self._clean_str(director)
        self._ensure_len(director_clean, 100, "Director")

        poster_clean = self._clean_str(poster_url)
        self._ensure_len(poster_clean, 500, "Poster URL")

        if year is not None:
            if not isinstance(year, int):
                raise ValueError("Year must be an integer if provided.")
            if year < 1888 or year > 2100:
                raise ValueError("Year must be between 1888 and 2100.")

        movie = Movie(
            name=title,
            director=director_clean,
            year=year,
            poster_url=poster_clean,
            user_id=user_id,
        )
        try:
            db.session.add(movie)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            raise
        return movie

    def update_movie(self, movie_id: int, new_title: str) -> Optional[Movie]:
        """Update the title of an existing movie.

        Args:
            movie_id: The movie's id (must be positive).
            new_title: The new title (required, max 200 chars).

        Returns:
            The updated :class:`Movie` or ``None`` if not found.

        Raises:
            ValueError: If inputs are invalid.
            SQLAlchemyError: On database failure.
        """
        if not isinstance(movie_id, int) or movie_id <= 0:
            raise ValueError("movie_id must be a positive integer.")

        title = self._clean_str(new_title)
        if not title:
            raise ValueError("New title cannot be empty.")
        self._ensure_len(title, 200, "Movie title")

        movie = Movie.query.get(movie_id)
        if not movie:
            return None

        movie.name = title
        try:
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            raise
        return movie

    def delete_movie(self, movie_id: int) -> bool:
        """Delete a movie by id.

        Args:
            movie_id: The movie's id (must be positive).

        Returns:
            True if deleted, False if the movie did not exist.

        Raises:
            ValueError: If ``movie_id`` is not positive.
            SQLAlchemyError: On database failure.
        """
        if not isinstance(movie_id, int) or movie_id <= 0:
            raise ValueError("movie_id must be a positive integer.")

        movie = Movie.query.get(movie_id)
        if not movie:
            return False

        try:
            db.session.delete(movie)
            db.session.commit()
        except SQLAlchemyError:
            db.session.rollback()
            raise
        return True
