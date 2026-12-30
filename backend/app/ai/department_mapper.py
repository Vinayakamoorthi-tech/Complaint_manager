"""Category-to-department mapping and database lookup helpers."""

from __future__ import annotations

from app.models.department import Department

CATEGORY_DEPARTMENT_MAP: dict[str, str] = {
    "Network": "IT Support",
    "Electrical": "Electrical Maintenance",
    "Infrastructure": "Civil Maintenance",
    "Cleanliness": "Housekeeping",
    "Other": "General Administration",
}


def get_recommended_department(category: str) -> str:
    """Return the responsible department name for a predicted complaint category."""
    if not isinstance(category, str) or category.strip() not in CATEGORY_DEPARTMENT_MAP:
        raise ValueError(
            f"Unsupported complaint category '{category}'. "
            f"Expected one of: {', '.join(CATEGORY_DEPARTMENT_MAP)}."
        )
    return CATEGORY_DEPARTMENT_MAP[category.strip()]


def get_all_departments() -> tuple[str, ...]:
    """Return all canonical department names in stable order."""
    return tuple(CATEGORY_DEPARTMENT_MAP.values())


def resolve_department_record(category: str) -> Department:
    """Fetch the Department database record corresponding to a category."""
    department_name = get_recommended_department(category)
    department = Department.query.filter_by(department_name=department_name).first()
    if department is None:
        raise LookupError(
            f"Department '{department_name}' is not initialized in the database. "
            "Run 'flask --app run init-db' to seed canonical departments."
        )
    return department
