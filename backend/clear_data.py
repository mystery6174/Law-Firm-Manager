import psycopg2

def clear_data():
    conn = psycopg2.connect(
        host='127.0.0.1', 
        port='5433', 
        database='law_firm_db', 
        user='postgres', 
        password='root123'
    )
    cursor = conn.cursor()
    
    tables_to_truncate = [
        'clients',
        'cases',
        'tasks',
        'hearings',
        'case_chronology',
        'case_precedents',
        'case_witnesses',
        'case_files',
        'case_notes',
        'legal_notices',
        'case_billing',
        'case_expenses',
        'reminder_logs',
        'case_strategies'
    ]
    
    try:
        # Using CASCADE in case there are foreign key constraints we missed
        query = f"TRUNCATE TABLE {', '.join(tables_to_truncate)} CASCADE;"
        cursor.execute(query)
        conn.commit()
        print("Successfully cleared tables:", tables_to_truncate)
    except Exception as e:
        print("Error clearing tables:", e)
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    clear_data()
