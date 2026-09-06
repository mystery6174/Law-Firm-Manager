import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate_auth():
    print("Starting database migration for Advocate Approval & Password Reset System...")
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )
    cursor = conn.cursor()

    # 1. Add approval_status column if it doesn't exist
    cursor.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'users' AND column_name = 'approval_status'
            ) THEN
                ALTER TABLE users ADD COLUMN approval_status VARCHAR(20) DEFAULT 'Approved';
            END IF;
        END $$;
    """)

    # 2. Add reset_token and reset_token_expires columns if they don't exist
    cursor.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (
                SELECT 1 FROM information_schema.columns 
                WHERE table_name = 'users' AND column_name = 'reset_token'
            ) THEN
                ALTER TABLE users ADD COLUMN reset_token VARCHAR(255);
                ALTER TABLE users ADD COLUMN reset_token_expires TIMESTAMP;
            END IF;
        END $$;
    """)

    # 3. Ensure existing users are Approved so existing advocates aren't locked out
    cursor.execute("UPDATE users SET approval_status = 'Approved' WHERE approval_status IS NULL;")

    conn.commit()
    cursor.close()
    conn.close()
    print("Migration complete! approval_status and reset_token fields successfully configured.")

if __name__ == '__main__':
    migrate_auth()
