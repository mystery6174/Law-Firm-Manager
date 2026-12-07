import psycopg2
import psycopg2.extras
from werkzeug.security import generate_password_hash
import datetime

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def setup():
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )
    cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    pwd_hash = generate_password_hash('password123')

    # 1. Upsert Senior Partner Demo Account
    cursor.execute("""
        INSERT INTO users (full_name, email, role, phone, password_hash, approval_status)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (email) DO UPDATE
        SET full_name = EXCLUDED.full_name,
            role = EXCLUDED.role,
            phone = EXCLUDED.phone,
            password_hash = EXCLUDED.password_hash,
            approval_status = EXCLUDED.approval_status
        RETURNING user_id;
    """, (
        'Senior Partner Demo',
        'test@lawfirm.com',
        'Senior Partner / Managing Partner',
        '9820011111',
        pwd_hash,
        'Approved'
    ))
    partner_id = cursor.fetchone()['user_id']
    print(f"Senior Partner test account ready: test@lawfirm.com (ID: {partner_id})")

    # 2. Upsert Associate Advocate Demo Account
    cursor.execute("""
        INSERT INTO users (full_name, email, role, phone, password_hash, approval_status)
        VALUES (%s, %s, %s, %s, %s, %s)
        ON CONFLICT (email) DO UPDATE
        SET full_name = EXCLUDED.full_name,
            role = EXCLUDED.role,
            phone = EXCLUDED.phone,
            password_hash = EXCLUDED.password_hash,
            approval_status = EXCLUDED.approval_status
        RETURNING user_id;
    """, (
        'Advocate Rahul Verma',
        'advocate@lawfirm.com',
        'Advocate',
        '9820022222',
        pwd_hash,
        'Approved'
    ))
    advocate_id = cursor.fetchone()['user_id']
    print(f"Advocate test account ready: advocate@lawfirm.com (ID: {advocate_id})")

    # 3. Check if cases already exist; if not, populate demo cases and clients
    cursor.execute("SELECT COUNT(*) AS count FROM cases;")
    case_count = cursor.fetchone()['count']

    if case_count == 0:
        print("Populating realistic sample cases and clients...")
        # Client 1
        cursor.execute("""
            INSERT INTO clients (full_name, contact_number, email)
            VALUES (%s, %s, %s) RETURNING client_id;
        """, ('Rajesh Sharma (Sharma Enterprises)', '9820154321', 'rajesh.sharma@sharmaent.com'))
        client1_id = cursor.fetchone()['client_id']

        # Client 2
        cursor.execute("""
            INSERT INTO clients (full_name, contact_number, email)
            VALUES (%s, %s, %s) RETURNING client_id;
        """, ('Sunita Patel', '9819987654', 'sunita.patel@gmail.com'))
        client2_id = cursor.fetchone()['client_id']

        # Client 3
        cursor.execute("""
            INSERT INTO clients (full_name, contact_number, email)
            VALUES (%s, %s, %s) RETURNING client_id;
        """, ('Global Tech Solutions Pvt Ltd', '9820011223', 'legal@globaltech.in'))
        client3_id = cursor.fetchone()['client_id']

        today = datetime.date.today()
        h1_date = (today + datetime.timedelta(days=4)).isoformat()
        h2_date = (today + datetime.timedelta(days=12)).isoformat()
        h3_date = (today + datetime.timedelta(days=18)).isoformat()

        # Case 1
        cursor.execute("""
            INSERT INTO cases (client_id, case_title, cnr_number, court_name, case_status, current_stage, lead_attorney_id, payment_status, description, filed_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING case_id;
        """, (
            client1_id,
            'Sharma Enterprises vs. Apex Logistics Ltd.',
            'MHCB010089422026',
            'Bombay High Court - Commercial Division',
            'Active',
            'Cross Examination',
            partner_id,
            'Partially Paid',
            'Breach of freight agreement and recovery suit arising from damaged container shipment.',
            (today - datetime.timedelta(days=60)).isoformat()
        ))
        case1_id = cursor.fetchone()['case_id']

        # Case 2
        cursor.execute("""
            INSERT INTO cases (client_id, case_title, cnr_number, court_name, case_status, current_stage, lead_attorney_id, payment_status, description, filed_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING case_id;
        """, (
            client2_id,
            'Sunita Patel v. Municipal Corporation of Greater Mumbai',
            'MHCB010014352026',
            'High Court of Judicature at Bombay',
            'Active',
            'Arguments on Interim Relief',
            advocate_id,
            'Paid',
            'Challenge to notice issued under Section 351 of MMC Act regarding structural repairs.',
            (today - datetime.timedelta(days=30)).isoformat()
        ))
        case2_id = cursor.fetchone()['case_id']

        # Case 3
        cursor.execute("""
            INSERT INTO cases (client_id, case_title, cnr_number, court_name, case_status, current_stage, lead_attorney_id, payment_status, description, filed_date)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING case_id;
        """, (
            client3_id,
            'Global Tech Solutions v. Innovatech Systems',
            'CCC050003092026',
            'City Civil Court, Mumbai',
            'Active',
            'Pleadings Completion',
            partner_id,
            'Pending',
            'Permanent injunction against trademark infringement and proprietary source code misappropriation.',
            (today - datetime.timedelta(days=15)).isoformat()
        ))
        case3_id = cursor.fetchone()['case_id']

        # Hearings
        cursor.execute("""
            INSERT INTO hearings (case_id, hearing_date, purpose)
            VALUES (%s, %s, %s);
        """, (case1_id, h1_date, 'Cross Examination of Defendant Witness'))

        cursor.execute("""
            INSERT INTO hearings (case_id, hearing_date, purpose)
            VALUES (%s, %s, %s);
        """, (case2_id, h2_date, 'Hearing on Ad-Interim Stay'))

        cursor.execute("""
            INSERT INTO hearings (case_id, hearing_date, purpose)
            VALUES (%s, %s, %s);
        """, (case3_id, h3_date, 'Issues Framing and Arguments on Injunction Application'))

        # Tasks
        t1_due = (today + datetime.timedelta(days=2)).isoformat()
        t2_due = (today + datetime.timedelta(days=3)).isoformat()
        t3_due = (today + datetime.timedelta(days=7)).isoformat()

        cursor.execute("""
            INSERT INTO tasks (case_id, title, due_date, status, assigned_by, assigned_to)
            VALUES (%s, %s, %s, %s, %s, %s);
        """, (case1_id, 'Finalize cross-examination questionnaire for Sharma case', t1_due, 'Pending', partner_id, partner_id))

        cursor.execute("""
            INSERT INTO tasks (case_id, title, due_date, status, assigned_by, assigned_to)
            VALUES (%s, %s, %s, %s, %s, %s);
        """, (case2_id, 'Compile compiled case law judgments for High Court bench', t2_due, 'In Progress', partner_id, advocate_id))

        cursor.execute("""
            INSERT INTO tasks (case_id, title, due_date, status, assigned_by, assigned_to)
            VALUES (%s, %s, %s, %s, %s, %s);
        """, (case3_id, 'Draft Written Statement & Replication response', t3_due, 'Pending', partner_id, advocate_id))

        # Legal notice demo
        cursor.execute("""
            INSERT INTO legal_notices (client_name, respondent_name, notice_date, tracking_number)
            VALUES (%s, %s, %s, %s);
        """, ('Sharma Enterprises', 'Apex Logistics Ltd.', today.isoformat(), 'EM987654321IN'))

        # Case Billing demo
        cursor.execute("""
            INSERT INTO case_billing (case_id, description, rate, hours, billed_by)
            VALUES (%s, %s, %s, %s, %s);
        """, (case1_id, 'Retainer & Initial Court Drafting Fee', 75000.00, 1.0, partner_id))

        cursor.execute("""
            INSERT INTO case_billing (case_id, description, rate, hours, billed_by)
            VALUES (%s, %s, %s, %s, %s);
        """, (case1_id, 'Cross Examination Hearing Appearance Fee', 75000.00, 1.0, partner_id))

        print("Sample cases, clients, hearings, and tasks successfully added!")

    conn.commit()
    cursor.close()
    conn.close()

if __name__ == "__main__":
    setup()
