import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate():
    print("Starting database migration for Case Strategy & Solver module...")
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )
    cursor = conn.cursor()

    # 1. Case Strategy table (one strategy record per case)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS case_strategies (
            strategy_id SERIAL PRIMARY KEY,
            case_id INT UNIQUE REFERENCES cases(case_id) ON DELETE CASCADE,
            theory_of_case TEXT,
            key_arguments TEXT,
            weaknesses_risks TEXT,
            applicable_sections TEXT,
            ai_argument_summary TEXT,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # 2. Case Precedents table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS case_precedents (
            precedent_id SERIAL PRIMARY KEY,
            case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
            title VARCHAR(255) NOT NULL,
            citation VARCHAR(255),
            court VARCHAR(150),
            ratio_decidendi TEXT,
            relevance TEXT,
            favorability VARCHAR(50) DEFAULT 'Favorable', -- Favorable, Unfavorable, Neutral
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # 3. Case Chronology table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS case_chronology (
            chronology_id SERIAL PRIMARY KEY,
            case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
            event_date DATE,
            event_title VARCHAR(255) NOT NULL,
            description TEXT,
            exhibit_ref VARCHAR(100),
            witness_ref VARCHAR(150),
            is_disputed BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    # 4. Case Witnesses & Cross Examination table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS case_witnesses (
            witness_id SERIAL PRIMARY KEY,
            case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
            witness_name VARCHAR(200) NOT NULL,
            witness_type VARCHAR(50) DEFAULT 'Prosecution', -- Prosecution, Defense, Expert, Eye Witness
            key_testimony TEXT,
            cross_examination_questions TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );
    """)

    conn.commit()
    cursor.close()
    conn.close()
    print("Migration finished successfully! All strategy & case solver tables created.")

if __name__ == '__main__':
    migrate()
