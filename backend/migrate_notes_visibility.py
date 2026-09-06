import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate():
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASS
        )
        cursor = conn.cursor()
        print("Connected to database.")

        print("Adding is_internal column to case_notes table if not exists...")
        cursor.execute("""
            ALTER TABLE case_notes 
            ADD COLUMN IF NOT EXISTS is_internal BOOLEAN DEFAULT FALSE;
        """)
        
        conn.commit()
        print("Migration completed successfully!")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print("Migration failed:", e)

if __name__ == "__main__":
    migrate()
