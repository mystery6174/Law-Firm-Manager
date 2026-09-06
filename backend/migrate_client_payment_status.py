import psycopg2

def run_migration():
    conn = psycopg2.connect(
        host="127.0.0.1",
        port="5433",
        database="law_firm_db",
        user="postgres",
        password="root123"
    )
    cursor = conn.cursor()
    
    # Add payment_status to clients
    try:
        cursor.execute("ALTER TABLE clients ADD COLUMN payment_status VARCHAR(20) DEFAULT 'Pending';")
        print("Added payment_status column to clients table")
    except psycopg2.errors.DuplicateColumn:
        conn.rollback()
        print("payment_status column already exists")
    except Exception as e:
        conn.rollback()
        print("Could not add payment_status column:", e)
        
    conn.commit()
    cursor.close()
    conn.close()
    print("Migration completed!")

if __name__ == '__main__':
    run_migration()
