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

        # 1. Add password_hash column if it does not exist
        print("Checking/adding password_hash column...")
        cursor.execute("""
            ALTER TABLE users 
            ADD COLUMN IF NOT EXISTS password_hash VARCHAR(255);
        """)
        
        # 2. Check and add unique constraint on email column
        print("Checking/adding unique constraint on email...")
        # Check if the constraint unique_email already exists
        cursor.execute("""
            SELECT conname 
            FROM pg_constraint 
            WHERE conname = 'unique_email';
        """)
        constraint_exists = cursor.fetchone()
        
        if not constraint_exists:
            cursor.execute("""
                ALTER TABLE users 
                ADD CONSTRAINT unique_email UNIQUE (email);
            """)
            print("Constraint unique_email added.")
        else:
            print("Constraint unique_email already exists.")
            
        conn.commit()
        print("Migration completed successfully!")
        
        cursor.close()
        conn.close()
    except Exception as e:
        print("Migration failed:", e)

if __name__ == "__main__":
    migrate()
