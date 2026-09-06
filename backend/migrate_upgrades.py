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
    
    columns_to_add = [
        ("opposing_counsel_name", "VARCHAR(255)"),
        ("opposing_counsel_phone", "VARCHAR(50)"),
        ("opposing_counsel_email", "VARCHAR(255)"),
        ("opposing_counsel_firm", "VARCHAR(255)"),
        ("opposing_notes", "TEXT")
    ]
    
    for col_name, col_type in columns_to_add:
        try:
            cursor.execute(f"ALTER TABLE cases ADD COLUMN {col_name} {col_type};")
            print(f"Added column {col_name} to cases table")
        except psycopg2.errors.DuplicateColumn:
            conn.rollback()
            print(f"Column {col_name} already exists in cases")
        except Exception as e:
            conn.rollback()
            print(f"Could not add column {col_name}:", e)
            
    conn.commit()
    cursor.close()
    conn.close()
    print("Migration completed!")

if __name__ == '__main__':
    run_migration()
