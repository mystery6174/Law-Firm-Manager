import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate_reminder_logs():
    try:
        conn = psycopg2.connect(
            host=DB_HOST, 
            port=DB_PORT, 
            database=DB_NAME, 
            user=DB_USER, 
            password=DB_PASS
        )
        cursor = conn.cursor()
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reminder_logs (
                reminder_id SERIAL PRIMARY KEY,
                event_type VARCHAR(20) NOT NULL,
                item_id INT NOT NULL,
                target_email VARCHAR(255) NOT NULL,
                sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        conn.commit()
        cursor.close()
        conn.close()
        print("reminder_logs migration successful!")
    except Exception as e:
        print("reminder_logs migration failed:", e)

if __name__ == "__main__":
    migrate_reminder_logs()
