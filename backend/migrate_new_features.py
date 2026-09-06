import psycopg2
import secrets

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate_new_features():
    try:
        conn = psycopg2.connect(
            host=DB_HOST, 
            port=DB_PORT, 
            database=DB_NAME, 
            user=DB_USER, 
            password=DB_PASS
        )
        cursor = conn.cursor()
        
        # 1. Add portal_token column to clients if not exists
        print("Checking/adding portal_token column in clients table...")
        cursor.execute("""
            ALTER TABLE clients 
            ADD COLUMN IF NOT EXISTS portal_token VARCHAR(64) UNIQUE;
        """)
        
        # 2. Populate portal_token for existing clients without token
        cursor.execute("SELECT client_id FROM clients WHERE portal_token IS NULL;")
        clients_without_token = cursor.fetchall()
        for c in clients_without_token:
            token = secrets.token_hex(16)
            cursor.execute("UPDATE clients SET portal_token = %s WHERE client_id = %s;", (token, c[0]))
            
        conn.commit()
        cursor.close()
        conn.close()
        print("migrate_new_features completed successfully!")
    except Exception as e:
        print("Migration failed:", e)

if __name__ == "__main__":
    migrate_new_features()
