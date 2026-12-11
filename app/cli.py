import click
from flask import current_app
from flask.cli import with_appcontext

from app.auth.security import hash_password, normalize_email
from app.extensions import db
from app.models.language import Language, UserLanguage
from app.models.user import Role, User, utcnow
from app.seeds import seed_all


def register_cli_commands(app):
    @app.cli.command("seed")
    @click.option("--with-demo-users/--no-demo-users", default=True, help="Seed sample demo student accounts.")
    @with_appcontext
    def seed_command(with_demo_users):
        """Seed roles, languages, achievements, 15 Python lessons, 40 problems, and initial setup."""
        summary = seed_all(include_demo_users=with_demo_users)
        click.echo(f"Codexing seed complete: {summary}")

    @app.cli.command("create-host")
    @click.option("--name", default=None, help="Host full name")
    @click.option("--email", default=None, help="Host email address")
    @click.option("--password", default=None, help="Host password")
    @with_appcontext
    def create_host_command(name, email, password):
        """Create or promote the platform HOST user."""
        host_name = (name or current_app.config.get("HOST_NAME") or "Madhav").strip()
        host_email = normalize_email(email or current_app.config.get("HOST_EMAIL") or "host@codexing.local")
        host_pw = password or current_app.config.get("HOST_PASSWORD") or "ChangeMeHost123!"

        host_role = Role.query.filter_by(name="HOST").first()
        if not host_role:
            seed_all(include_demo_users=False)
            host_role = Role.query.filter_by(name="HOST").first()

        py_lang = Language.query.filter_by(slug="python").first()
        user = User.query.filter_by(email=host_email).first()
        if user:
            user.role_id = host_role.id
            user.status = "active"
            user.email_verified = True
            user.onboarding_completed = True
            if password:
                user.password_hash = hash_password(host_pw)
            db.session.commit()
            click.echo(f"Updated existing user '{host_email}' as HOST.")
            return

        user = User(
            full_name=host_name,
            email=host_email,
            password_hash=hash_password(host_pw),
            role_id=host_role.id,
            status="active",
            email_verified=True,
            email_verified_at=utcnow(),
            onboarding_completed=True,
            preferred_language_id=py_lang.id if py_lang else None,
        )
        db.session.add(user)
        db.session.flush()
        if py_lang:
            db.session.add(UserLanguage(user_id=user.id, language_id=py_lang.id, is_primary=True))
        db.session.commit()
        click.echo(f"Created HOST account: {host_email}")
