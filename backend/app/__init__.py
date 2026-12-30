"""Flask application factory, error handlers, JWT callbacks, and CLI commands."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import click
from flask import Flask, jsonify
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from werkzeug.exceptions import HTTPException

from app.ai.department_mapper import get_all_departments
from app.ai.model_loader import ModelNotLoadedError, init_ai_models
from app.extensions import cors, db, jwt
from app.models.department import Department
from app.models.staff import ALLOWED_ROLES, Staff
from app.routes.admin_routes import admin_bp
from app.routes.auth_routes import auth_bp
from app.routes.complaint_routes import complaint_bp
from app.routes.staff_routes import staff_bp
from app.services.auth_service import AuthError
from app.services.complaint_service import ServiceError
from config import ProductionConfig, get_config

logger = logging.getLogger(__name__)


def _register_error_handlers(app: Flask) -> None:
    @app.errorhandler(ServiceError)
    def handle_service_error(exc: ServiceError):
        return jsonify({"error": exc.message}), exc.status_code

    @app.errorhandler(AuthError)
    def handle_auth_error(exc: AuthError):
        return jsonify({"error": exc.message}), exc.status_code

    @app.errorhandler(ModelNotLoadedError)
    def handle_model_unavailable(exc: ModelNotLoadedError):
        return jsonify({"error": str(exc)}), 503

    @app.errorhandler(LookupError)
    def handle_lookup_error(exc: LookupError):
        return jsonify({"error": str(exc)}), 500

    @app.errorhandler(ValueError)
    def handle_value_error(exc: ValueError):
        return jsonify({"error": str(exc)}), 400

    @app.errorhandler(IntegrityError)
    def handle_integrity_error(_exc: IntegrityError):
        db.session.rollback()
        return jsonify({"error": "Database constraint violation."}), 409

    @app.errorhandler(SQLAlchemyError)
    def handle_sqlalchemy_error(exc: SQLAlchemyError):
        db.session.rollback()
        logger.exception("Database error encountered: %s", exc)
        return jsonify({"error": "Database operation failed."}), 500

    @app.errorhandler(HTTPException)
    def handle_http_exception(exc: HTTPException):
        message = (
            "Uploaded file exceeds the maximum allowed size."
            if exc.code == 413
            else (exc.description or exc.name)
        )
        return jsonify({"error": message}), exc.code or 500

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception):
        logger.exception("Unhandled server exception: %s", exc)
        return jsonify({"error": "An unexpected internal error occurred."}), 500


def _register_jwt_callbacks() -> None:
    @jwt.unauthorized_loader
    def missing_token_callback(reason: str):
        return jsonify({"error": f"Authentication required: {reason}"}), 401

    @jwt.invalid_token_loader
    def invalid_token_callback(reason: str):
        return jsonify({"error": f"Invalid authentication token: {reason}"}), 401

    @jwt.expired_token_loader
    def expired_token_callback(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has expired."}), 401

    @jwt.revoked_token_loader
    def revoked_token_callback(_jwt_header, _jwt_payload):
        return jsonify({"error": "Authentication token has been revoked."}), 401


def seed_departments() -> list[str]:
    """Ensure all canonical departments exist in the database (idempotent)."""
    created: list[str] = []
    for dept_name in get_all_departments():
        if Department.query.filter_by(department_name=dept_name).first() is None:
            db.session.add(Department(department_name=dept_name))
            created.append(dept_name)
    if created:
        db.session.commit()
    return created


def _register_cli_commands(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db_command() -> None:
        """Create database tables and seed canonical departments."""
        db.create_all()
        created = seed_departments()
        if created:
            click.echo(f"Created departments: {', '.join(created)}")
        else:
            click.echo("Database initialized; all canonical departments already exist.")

    @app.cli.command("create-user")
    @click.option("--name", required=True, help="Full name of the Admin or Staff user.")
    @click.option("--email", required=True, help="Login email address.")
    @click.option(
        "--role",
        type=click.Choice(ALLOWED_ROLES, case_sensitive=False),
        required=True,
        help="Account role: Admin or Staff.",
    )
    @click.option(
        "--department",
        default=None,
        help="Department name (required for Staff, optional for Admin).",
    )
    def create_user_command(
        name: str,
        email: str,
        role: str,
        department: str | None,
    ) -> None:
        """Create an Admin or Staff account without hardcoding passwords."""
        normalized_role = role.capitalize()
        normalized_email = email.strip().lower()

        if Staff.query.filter_by(email=normalized_email).first() is not None:
            raise click.ClickException(f"User with email '{normalized_email}' already exists.")

        department_id: int | None = None
        if normalized_role == "Staff" and not department:
            raise click.ClickException("--department is required when creating a Staff account.")

        if department:
            dept_record = Department.query.filter_by(department_name=department.strip()).first()
            if dept_record is None:
                raise click.ClickException(
                    f"Department '{department}' not found. Run 'flask --app run init-db' first."
                )
            department_id = dept_record.department_id

        password = os.getenv("USER_PASSWORD") or click.prompt(
            "Password (min 8 chars)", hide_input=True, confirmation_prompt=True
        )
        staff = Staff(
            name=name.strip(),
            email=normalized_email,
            role=normalized_role,
            department_id=department_id,
        )
        staff.set_password(password)
        db.session.add(staff)
        db.session.commit()
        click.echo(f"Created {normalized_role} user '{staff.email}' (staff_id={staff.staff_id}).")


def create_app(config_name: str | None = None, config_overrides: dict | None = None) -> Flask:
    """Create and configure the Flask application instance."""
    app = Flask(__name__)

    config_cls = get_config(config_name)
    app.config.from_object(config_cls)
    if config_overrides:
        app.config.update(config_overrides)

    if config_cls is ProductionConfig and not config_overrides:
        ProductionConfig.validate()

    Path(app.config["UPLOAD_FOLDER"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    cors.init_app(app, resources={r"/api/*": {"origins": app.config["CORS_ORIGINS"]}})

    _register_jwt_callbacks()
    _register_error_handlers(app)
    _register_cli_commands(app)

    init_ai_models(app)

    app.register_blueprint(complaint_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(staff_bp)

    @app.get("/api/health")
    def health_check():
        models_loaded = app.extensions.get("ai_models") is not None
        return jsonify({"status": "ok", "models_loaded": models_loaded}), 200

    return app
