"""Install the PostgreSQL vector schema and provision the application role."""

import os
import re

from psycopg import Error, sql
from sqlalchemy import text

from common.db.session import engine


def provision_runtime_role(conn, username, password):
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,62}", username) or username.startswith("pg_"):
        raise ValueError("POSTGRES_APP_USER must be a PostgreSQL role name using lowercase ASCII.")
    if not re.fullmatch(r"[A-Za-z0-9_-]{32,}", password):
        raise ValueError("POSTGRES_APP_PASSWORD must contain at least 32 URL-safe characters.")
    driver = conn.connection.driver_connection
    role = sql.Identifier(username)
    with driver.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(481030427)")
        cursor.execute("""
            SELECT oid, rolname = current_user OR rolsuper OR rolcreatedb
                OR rolcreaterole OR rolreplication OR rolbypassrls
                OR EXISTS (SELECT FROM pg_auth_members WHERE member = pg_roles.oid)
                OR EXISTS (SELECT FROM pg_shdepend
                           WHERE refclassid = 'pg_authid'::regclass
                             AND refobjid = pg_roles.oid AND deptype = 'o')
            FROM pg_roles WHERE rolname = %s
        """, (username,))
        existing = cursor.fetchone()
        if existing and existing[1]:
            raise ValueError("The configured application role already has administrative privileges or owns objects.")

        options = sql.SQL("LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOREPLICATION NOBYPASSRLS")
        verifier = driver.pgconn.encrypt_password(
            password.encode("ascii"), username.encode("ascii"), b"scram-sha-256"
        ).decode("ascii")
        action = sql.SQL("ALTER ROLE" if existing else "CREATE ROLE")
        try:
            cursor.execute(sql.SQL("{} {} WITH {} PASSWORD {}").format(
                action, role, options, sql.Literal(verifier)
            ))
        except Error:
            raise RuntimeError("Could not configure the PostgreSQL application role.") from None

        cursor.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        cursor.execute(sql.SQL("REVOKE ALL ON SCHEMA public FROM {}").format(role))
        cursor.execute(sql.SQL("REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {}").format(role))
        cursor.execute(sql.SQL("REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {}").format(role))
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        cursor.execute(sql.SQL("GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO {}").format(role))
        cursor.execute(sql.SQL("GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {}").format(role))
        cursor.execute(sql.SQL(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO {}"
        ).format(role))
        cursor.execute(sql.SQL(
            "ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO {}"
        ).format(role))
        cursor.execute("SELECT to_regclass('public.alembic_version')")
        if cursor.fetchone()[0]:
            cursor.execute(sql.SQL("REVOKE ALL ON TABLE public.alembic_version FROM {}").format(role))


def main():
    username = os.getenv("POSTGRES_APP_USER", "")
    password = os.getenv("POSTGRES_APP_PASSWORD", "")
    if bool(username) != bool(password):
        raise ValueError("Set both POSTGRES_APP_USER and POSTGRES_APP_PASSWORD.")
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS rag_vectors (
                collection text NOT NULL,
                version text NOT NULL,
                id text NOT NULL,
                document text NOT NULL,
                metadata jsonb NOT NULL,
                embedding vector(384) NOT NULL,
                PRIMARY KEY (collection, version, id)
            )
        """))
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_rag_vectors_metadata
            ON rag_vectors USING gin (metadata jsonb_path_ops)
        """))
        if username:
            provision_runtime_role(conn, username, password)


if __name__ == "__main__":
    main()
