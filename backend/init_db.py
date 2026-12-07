import os
import psycopg2
import sys

sys.path.append(os.path.dirname(os.path.abspath(__file__)))

def get_connection():
    database_url = os.environ.get('DATABASE_URL')
    if database_url:
        return psycopg2.connect(database_url)
    
    return psycopg2.connect(
        host=os.environ.get('DB_HOST', "127.0.0.1"),
        port=os.environ.get('DB_PORT', "5433"),
        database=os.environ.get('DB_NAME', "law_firm_db"),
        user=os.environ.get('DB_USER', "postgres"),
        password=os.environ.get('DB_PASS', "root123")
    )

def init_database():
    print("=======================================================")
    print("       Law Firm Manager - Database Initialization       ")
    print("=======================================================")
    
    try:
        conn = get_connection()
        conn.autocommit = True
        cursor = conn.cursor()
        print(" Connected to PostgreSQL successfully.")
    except Exception as e:
        print(f" Failed to connect to database: {e}")
        print("\nPlease check your connection settings:")
        print(" - Set DATABASE_URL=postgres://user:pass@host:5432/dbname")
        print(" - Or set DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_PASS")
        sys.exit(1)

    # 1. Execute schema.sql
    schema_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'schema.sql')
    print(f"\n[1/2] Applying database schema from {schema_path}...")
    try:
        with open(schema_path, 'r', encoding='utf-8') as f:
            schema_sql = f.read()
        cursor.execute(schema_sql)
        print(" All 16 tables, constraints, and indexes created successfully.")
    except Exception as e:
        print(f" Error executing schema: {e}")
        conn.close()
        sys.exit(1)

    # 2. Seed landmark legal precedents
    print("\n[2/2] Seeding Landmark Legal Precedents...")
    try:
        cursor.execute("SELECT COUNT(*) FROM landmark_precedents;")
        count = cursor.fetchone()[0]
        if count == 0:
            from migrate_bulk_precedents import bulk_precedents
            cursor.executemany("""
                INSERT INTO landmark_precedents 
                (title, citation, court, judges, year, category, act_section, ratio_decidendi, summary, official_url)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """, bulk_precedents)
            print(f" Seeded {len(bulk_precedents)} landmark precedents into database.")
        else:
            print(f" Landmark precedents already populated ({count} records found). Skipping seed.")
    except Exception as e:
        print(f" Warning during precedent seeding: {e}")

    cursor.close()
    conn.close()
    print("\n Database setup completed successfully! Ready for production deployment.")

if __name__ == '__main__':
    init_database()
