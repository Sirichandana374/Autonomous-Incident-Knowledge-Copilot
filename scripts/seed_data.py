"""Database seed script for local development (roles, sample users, incidents, historical memory)."""

import json
import os
from pathlib import Path

from shared.database.base import SessionLocal
from shared.database.models import HistoricalIncident, Incident, Organization, Role, User, UserRole
from shared.rag.embeddings import get_embedding_service
from shared.security.passwords import hash_password
from shared.security.rbac import RoleName


def seed() -> None:
    dev_password = os.getenv("DEV_SEED_PASSWORD", "CopilotDev123!")
    with SessionLocal() as db:
        org = db.query(Organization).filter(Organization.slug == "acme-sre").first()
        if not org:
            org = Organization(name="Acme SRE", slug="acme-sre")
            db.add(org)
            db.flush()

        role_map: dict[str, Role] = {}
        for r in RoleName:
            role = db.query(Role).filter(Role.name == r.value).first()
            if not role:
                role = Role(name=r.value, description=f"{r.value} role")
                db.add(role)
                db.flush()
            role_map[r.value] = role

        sample_users = [
            ("admin@acme-sre.com", "Alex Admin", RoleName.ADMIN.value),
            ("manager@acme-sre.com", "Morgan Manager", RoleName.INCIDENT_MANAGER.value),
            ("engineer@acme-sre.com", "Sam Support", RoleName.SUPPORT_ENGINEER.value),
            ("viewer@acme-sre.com", "Val Viewer", RoleName.VIEWER.value),
        ]
        for email, name, rname in sample_users:
            if not db.query(User).filter(User.email == email).first():
                u = User(
                    organization_id=org.id,
                    email=email,
                    full_name=name,
                    password_hash=hash_password(dev_password),
                )
                db.add(u)
                db.flush()
                db.add(UserRole(user_id=u.id, role_id=role_map[rname].id))

        hist_file = Path("data/incidents/historical_incidents.json")
        if hist_file.exists() and db.query(HistoricalIncident).filter(HistoricalIncident.organization_id == org.id).count() == 0:
            embedder = get_embedding_service()
            items = json.loads(hist_file.read_text(encoding="utf-8"))
            for item in items:
                vec = embedder.embed_query(f"{item['title']} {item['symptoms']} {item['root_cause']}")
                db.add(
                    HistoricalIncident(
                        organization_id=org.id,
                        title=item["title"],
                        symptoms=item["symptoms"],
                        root_cause=item["root_cause"],
                        applied_resolution=item["applied_resolution"],
                        severity=item["severity"],
                        category=item["category"],
                        embedding=vec,
                    )
                )

        if db.query(Incident).filter(Incident.organization_id == org.id).count() == 0:
            db.add(
                Incident(
                    organization_id=org.id,
                    title="Authentication API returning HTTP 500",
                    description="Users are unable to log in to the application. API requests to /api/v1/login are returning HTTP 500 errors.",
                    severity="critical",
                    status="open",
                    category="authentication",
                )
            )
            db.add(
                Incident(
                    organization_id=org.id,
                    title="Database connection pool exhaustion on order-db-proxy",
                    description="API pods report OperationalError: connection pool exhausted (active=50, max=50).",
                    severity="high",
                    status="open",
                    category="database",
                )
            )

        db.commit()
    print("Database seeded successfully.")


if __name__ == "__main__":
    seed()
