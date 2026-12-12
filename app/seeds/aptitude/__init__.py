"""Aptitude Arena seed package."""

from app.seeds.aptitude.seed_aptitude import (
    get_or_create_daily_aptitude_challenge,
    seed_aptitude,
)

__all__ = ["seed_aptitude", "get_or_create_daily_aptitude_challenge"]
