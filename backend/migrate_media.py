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

        # Create case_files table
        print("Creating case_files table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS case_files (
                file_id SERIAL PRIMARY KEY,
                case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
                file_name VARCHAR(255) NOT NULL,
                file_path VARCHAR(255) NOT NULL,
                file_type VARCHAR(50) NOT NULL,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                uploaded_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL
            );
        """)

        # Create case_notes table
        print("Creating case_notes table...")
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS case_notes (
                note_id SERIAL PRIMARY KEY,
                case_id INTEGER NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
                note_text TEXT NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                created_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL
            );
        """)
        
        conn.commit()
        print("Migration for case media completed successfully!")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print("Migration failed:", e)

if __name__ == "__main__":
    migrate()
