import psycopg2

def promote_user():
    conn = psycopg2.connect(
        host='127.0.0.1', 
        port='5433', 
        database='law_firm_db', 
        user='postgres', 
        password='root123'
    )
    cursor = conn.cursor()
    
    try:
        cursor.execute("UPDATE users SET role = 'Senior Partner' WHERE email = 'adityaasonar22@gmail.com'")
        if cursor.rowcount > 0:
            print("Successfully promoted adityaasonar22@gmail.com to Senior Partner.")
        else:
            print("User adityaasonar22@gmail.com not found.")
        conn.commit()
    except Exception as e:
        print("Error:", e)
        conn.rollback()
    finally:
        cursor.close()
        conn.close()

if __name__ == "__main__":
    promote_user()
