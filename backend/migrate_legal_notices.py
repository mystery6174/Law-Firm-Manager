import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate():
    conn = psycopg2.connect(
        host=DB_HOST, 
        port=DB_PORT, 
        database=DB_NAME, 
        user=DB_USER, 
        password=DB_PASS
    )
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS legal_notices (
            notice_id SERIAL PRIMARY KEY,
            client_name VARCHAR(255) NOT NULL,
            respondent_name VARCHAR(255) NOT NULL,
            notice_date DATE NOT NULL,
            tracking_number VARCHAR(100),
            document_filename VARCHAR(255),
            document_original_name VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    conn.commit()
    cursor.close()
    conn.close()
    print("[MIGRATION SUCCESS] Table 'legal_notices' created or verified!")

if __name__ == "__main__":
    migrate()
