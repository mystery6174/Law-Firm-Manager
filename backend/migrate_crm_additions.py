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
    
    # 1. Add current_stage to cases
    try:
        cursor.execute("ALTER TABLE cases ADD COLUMN current_stage VARCHAR(100) DEFAULT 'Filing Stage';")
        print("Added current_stage column to cases table")
    except psycopg2.errors.DuplicateColumn:
        conn.rollback()
        print("current_stage column already exists")
    except Exception as e:
        conn.rollback()
        print("Could not add current_stage:", e)
        
    # 2. Add category to case_files
    try:
        cursor.execute("ALTER TABLE case_files ADD COLUMN category VARCHAR(100) DEFAULT 'General';")
        print("Added category column to case_files table")
    except psycopg2.errors.DuplicateColumn:
        conn.rollback()
        print("category column already exists")
    except Exception as e:
        conn.rollback()
        print("Could not add category:", e)
        
    # 3. Create case_billing table
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS case_billing (
                billing_id SERIAL PRIMARY KEY,
                case_id INTEGER REFERENCES cases(case_id) ON DELETE CASCADE,
                description TEXT NOT NULL,
                rate NUMERIC(10, 2) NOT NULL,
                hours NUMERIC(5, 2) NOT NULL,
                billed_by INTEGER REFERENCES users(user_id) ON DELETE SET NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        print("Created case_billing table if not exists")
    except Exception as e:
        conn.rollback()
        print("Could not create case_billing table:", e)
    
    # 4. Create case_expenses table
    try:
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS case_expenses (
                expense_id SERIAL PRIMARY KEY,
                case_id INTEGER REFERENCES cases(case_id) ON DELETE CASCADE,
                description TEXT NOT NULL,
                amount NUMERIC(10, 2) NOT NULL,
                incurred_date DATE DEFAULT CURRENT_DATE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        print("Created case_expenses table if not exists")
    except Exception as e:
        conn.rollback()
        print("Could not create case_expenses table:", e)
    
    conn.commit()
    cursor.close()
    conn.close()
    print("Migration finished successfully!")

if __name__ == '__main__':
    run_migration()
