import psycopg2
from psycopg2 import sql
from application.config import LocalDevelopmentConfig
from psycopg2.extras import RealDictCursor

config = LocalDevelopmentConfig()


# --------------------------------------------------------------------------
# Database Connection Utilities
# --------------------------------------------------------------------------

def get_server_connection():
    """Connects to PostgreSQL server (without specifying a database)."""
    return psycopg2.connect(
        dbname='postgres',
        user=config.POSTGRES['user'],
        password=config.POSTGRES['password'],
        host=config.POSTGRES['host'],
        port=config.POSTGRES['port']
    )


def get_connection():
    """Connects directly to the project database."""
    return psycopg2.connect(
        dbname=config.POSTGRES['database'],
        user=config.POSTGRES['user'],
        password=config.POSTGRES['password'],
        host=config.POSTGRES['host'],
        port=config.POSTGRES['port']
    )


# --------------------------------------------------------------------------
# Database Initialization
# --------------------------------------------------------------------------

def create_database():
    """Creates the project database if it doesn’t already exist."""
    dbname = config.POSTGRES['database']
    conn = get_server_connection()
    conn.autocommit = True
    cur = conn.cursor(cursor_factory=RealDictCursor)

    cur.execute(sql.SQL("SELECT 1 FROM pg_database WHERE datname = %s;"), [dbname])
    exists = cur.fetchone()

    if not exists:
        cur.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(dbname)))
        print(f"Database '{dbname}' created.")
    else:
        print(f"Database '{dbname}' already exists.")

    cur.close()
    conn.close()


def create_tables():
    """Creates all required tables in the correct order."""
    conn = get_connection()
    cur = conn.cursor()

    # --- Create tables in dependency-safe order ---
    table_queries = [

        # Admin
        """
        CREATE TABLE IF NOT EXISTS admin (
            admin_id SERIAL PRIMARY KEY,
            email_id VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(100) NOT NULL,
            name VARCHAR(100) NOT NULL,
            login_status INTEGER DEFAULT 0
        );
        """,

        # Customer
        """
        CREATE TABLE IF NOT EXISTS customer (
            customer_id SERIAL PRIMARY KEY,
            email_id VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(100) NOT NULL,
            name VARCHAR(100) NOT NULL,
            address TEXT NOT NULL,
            city VARCHAR(50) NOT NULL,
            pincode INTEGER NOT NULL,
            phone_no BIGINT NOT NULL,
            rating FLOAT DEFAULT 0.0,
            login_status INTEGER DEFAULT 0,
            status VARCHAR(50) DEFAULT 'active'
        );
        """,

        # Service
        """
        CREATE TABLE IF NOT EXISTS service (
            service_id SERIAL PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            description TEXT NOT NULL,
            base_price INTEGER NOT NULL,
            time_required INTEGER NOT NULL,
            type VARCHAR(50) NOT NULL
        );
        """,

        # Professional
        """
        CREATE TABLE IF NOT EXISTS professional (
            professional_id SERIAL PRIMARY KEY,
            email_id VARCHAR(100) UNIQUE NOT NULL,
            password VARCHAR(100) NOT NULL,
            name VARCHAR(100) NOT NULL,
            service_id INTEGER REFERENCES service(service_id) ON DELETE SET NULL,
            experience INTEGER NOT NULL,
            resume BYTEA,
            address TEXT NOT NULL,
            city VARCHAR(50) NOT NULL,
            pincode INTEGER NOT NULL,
            phone_no BIGINT NOT NULL,
            rating FLOAT DEFAULT 0.0,
            status VARCHAR(50) DEFAULT 'under-verification',
            login_status INTEGER DEFAULT 0
        );
        """,

        # Service Requests
        """
        CREATE TABLE IF NOT EXISTS service_requests (
            request_id SERIAL PRIMARY KEY,
            req_customer_id INTEGER REFERENCES customer(customer_id) ON DELETE CASCADE,
            req_service_id INTEGER REFERENCES service(service_id) ON DELETE CASCADE,
            request_date DATE NOT NULL,
            request_status VARCHAR(50) DEFAULT 'Requested'
        );
        """,

        # Professional Requests
        """
        CREATE TABLE IF NOT EXISTS professional_requests (
            prof_request_id SERIAL PRIMARY KEY,
            request_id INTEGER REFERENCES service_requests(request_id) ON DELETE CASCADE,
            professional_id INTEGER REFERENCES professional(professional_id) ON DELETE CASCADE
        );
        """,

        # Customer Ratings
        """
        CREATE TABLE IF NOT EXISTS customer_rating (
            rating_id SERIAL PRIMARY KEY,
            rcustomer_id INTEGER REFERENCES customer(customer_id) ON DELETE CASCADE,
            rprofessional_id INTEGER REFERENCES professional(professional_id) ON DELETE CASCADE,
            rrequest_id INTEGER REFERENCES service_requests(request_id) ON DELETE CASCADE,
            stars INTEGER CHECK (stars BETWEEN 1 AND 5),
            comments TEXT
        );
        """,

        # Professional Ratings
        """
        CREATE TABLE IF NOT EXISTS professional_rating (
            rating_id SERIAL PRIMARY KEY,
            rprofessional_id INTEGER REFERENCES professional(professional_id) ON DELETE CASCADE,
            rcustomer_id INTEGER REFERENCES customer(customer_id) ON DELETE CASCADE,
            rrequest_id INTEGER REFERENCES service_requests(request_id) ON DELETE CASCADE,
            stars INTEGER CHECK (stars BETWEEN 1 AND 5),
            comments TEXT
        );
        """,

        # Default Admin (insert if missing)
        """
        INSERT INTO admin (email_id, password, name, login_status)
        VALUES ('admin@admin.com', '@Aa111223', 'Admin', 0)
        ON CONFLICT (email_id) DO NOTHING;
        """
    ]

    for query in table_queries:
        cur.execute(query)

    conn.commit()
    cur.close()
    conn.close()
    print("All tables verified/created successfully (correct order).")


# --------------------------------------------------------------------------
# Generic Query Executor
# --------------------------------------------------------------------------

def execute_query(query, params=None, fetch=False, fetchone=False):
    """
    Executes SQL queries safely.
    - fetch=True → returns list of rows
    - fetchone=True → returns single row
    """
    conn = get_connection()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute(query, params or ())
    result = None
    if fetchone:
        result = cur.fetchone()
    elif fetch:
        result = cur.fetchall()
    conn.commit()
    cur.close()
    conn.close()
    return result
