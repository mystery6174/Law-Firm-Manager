import psycopg2

conn = psycopg2.connect(
    host='127.0.0.1', 
    port='5433', 
    database='law_firm_db', 
    user='postgres', 
    password='root123'
)
cursor = conn.cursor()
cursor.execute("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'")
tables = [row[0] for row in cursor.fetchall()]
print(tables)
