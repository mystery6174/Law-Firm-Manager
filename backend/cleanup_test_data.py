import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def cleanup():
    conn = psycopg2.connect(
        host=DB_HOST, 
        port=DB_PORT, 
        database=DB_NAME, 
        user=DB_USER, 
        password=DB_PASS
    )
    cursor = conn.cursor()

    print("--- STARTING DATABASE TEST DATA CLEANUP ---")

    # 1. Delete generated test script cases
    test_case_titles = [
        'Allocation Case Title',
        'CRM Case Title',
        'State of Maharashtra v. Solver Client',
        'State v. T',
        'Test Calendar Case',
        'Arnesh Kumar Reliance Matter',
        'Test Case Title'
    ]

    cursor.execute("DELETE FROM cases WHERE case_title = ANY(%s) OR case_title LIKE 'Test%%';", (test_case_titles,))
    cases_deleted = cursor.rowcount
    print(f"[SUCCESS] Cleared {cases_deleted} generated test script cases.")

    # 2. Delete generated test script clients
    test_client_names = [
        'CRM Client',
        'Allocation Client',
        'Test Client',
        'Strategy Test Client',
        'eCourts Client',
        'Client 1'
    ]
    cursor.execute("DELETE FROM clients WHERE full_name = ANY(%s) OR full_name LIKE 'Test%%' OR email LIKE '%%@test.com';", (test_client_names,))
    clients_deleted = cursor.rowcount
    print(f"[SUCCESS] Cleared {clients_deleted} generated test script clients.")

    # 3. Delete generated test script advocates & accounts
    # Preserve real accounts: adityaasonar22@gmail.com, SONARNILAKSHI@GMAIL.COM, mystery6174315@gmail.com, abc@gmail.com
    cursor.execute("""
        DELETE FROM users 
        WHERE LOWER(email) NOT IN (
            'adityaasonar22@gmail.com',
            'sonarnilakshi@gmail.com',
            'mystery6174315@gmail.com',
            'abc@gmail.com'
        );
    """)
    users_deleted = cursor.rowcount
    print(f"[SUCCESS] Cleared {users_deleted} generated test script advocate accounts.")

    conn.commit()

    # 3. Print remaining real accounts and active cases
    cursor.execute("SELECT user_id, full_name, email, role, approval_status FROM users ORDER BY user_id ASC;")
    remaining_users = cursor.fetchall()
    print("\n--- PRESERVED REAL ADVOCATES & ACCOUNTS ---")
    for u in remaining_users:
        print(f"  * ID {u[0]}: {u[1]} ({u[2]}) - Role: {u[3]} [Status: {u[4]}]")

    cursor.execute("SELECT case_id, case_title, current_stage, payment_status FROM cases ORDER BY case_id ASC;")
    remaining_cases = cursor.fetchall()
    print("\n--- PRESERVED REAL MATTERS & CASES ---")
    for c in remaining_cases:
        print(f"  * Case #{c[0]}: {c[1]} (Stage: {c[2]}, Payment: {c[3]})")

    cursor.execute("SELECT client_id, full_name, email, contact_number FROM clients ORDER BY client_id ASC;")
    remaining_clients = cursor.fetchall()
    print("\n--- PRESERVED REAL CLIENTS ---")
    for cl in remaining_clients:
        print(f"  * Client #{cl[0]}: {cl[1]} (Email: {cl[2]}, Contact: {cl[3]})")

    cursor.close()
    conn.close()

if __name__ == "__main__":
    cleanup()
