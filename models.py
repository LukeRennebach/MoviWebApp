"""Database models for MoviWeb App.

Defines User and Movie SQLAlchemy models with basic validation and clear
relationships. Keep field names consistent across the app (Movie.name).
"""
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class User(db.Model):
    """Application user.

    Attributes:
        id: Primary key.
        name: Display name of the user (required, max 100 chars).
        movies: One-to-many relationship to Movie with delete-orphan cascade.
    """
    __tablename__ = 'user'

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)

    # one-to-many relationship
    movies = db.relationship('Movie', backref='user', lazy=True, cascade='all, delete-orphan')

    def __repr__(self):
        return f'<User {self.name}>'


class Movie(db.Model):
    """A movie entry belonging to a user.

    Attributes:
        id: Primary key.
        name: Movie title (required, max 200 chars).
        director: Optional director name (max 100 chars).
        year: Optional release year (validated range via constraint).
        poster_url: Optional poster URL/path (max 500 chars).
        user_id: Foreign key to User.id (required).
    """
    __tablename__ = 'movie'
    __table_args__ = (
        db.CheckConstraint('year IS NULL OR (year >= 1888 AND year <= 2100)', name='ck_movie_year_range'),
        db.Index('ix_movie_user_id', 'user_id'),
        db.Index('ix_movie_year', 'year'),
    )

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    director = db.Column(db.String(100))
    year = db.Column(db.Integer)
    poster_url = db.Column(db.String(500))

    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)

    def __repr__(self):
        return f'<Movie {self.name}>'