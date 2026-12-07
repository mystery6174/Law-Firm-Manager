import psycopg2
import psycopg2.extras
import datetime
import os
import smtplib
import json
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

DATABASE_URL = os.environ.get('DATABASE_URL')
DB_HOST = os.environ.get('DB_HOST', "127.0.0.1")
DB_PORT = os.environ.get('DB_PORT', "5433")
DB_NAME = os.environ.get('DB_NAME', "law_firm_db")
DB_USER = os.environ.get('DB_USER', "postgres")
DB_PASS = os.environ.get('DB_PASS', "root123")

def get_db_connection():
    if DATABASE_URL:
        return psycopg2.connect(DATABASE_URL)
    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )

def get_email_credentials():
    gmail_user = os.environ.get('GMAIL_USER')
    gmail_app_password = os.environ.get('GMAIL_APP_PASSWORD')
    
    # Try to load from email_config.json as a fallback
    config_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'email_config.json')
    if os.path.exists(config_path):
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
                val_user = config.get('GMAIL_USER')
                val_pass = config.get('GMAIL_APP_PASSWORD')
                
                # Use values from config file if they are not default templates and env variables are empty
                if val_user and "your.email" not in val_user:
                    gmail_user = val_user
                if val_pass and "your-16-char" not in val_pass:
                    gmail_app_password = val_pass
        except Exception as e:
            print("Failed to read email_config.json:", e)
            
    return gmail_user, gmail_app_password

def send_real_email_via_gmail(to_email, subject, body):
    """
    Attempts to send a real email using Gmail SMTP.
    Requires environment variables or email_config.json fields.
    """
    gmail_user, gmail_app_password = get_email_credentials()
    
    if not gmail_user or not gmail_app_password:
        return False
        
    try:    
        msg = MIMEMultipart()
        msg['From'] = gmail_user
        msg['To'] = to_email
        msg['Subject'] = subject
        
        msg.attach(MIMEText(body, 'plain', 'utf-8'))
        
        # Connect to Gmail SMTP on TLS port 587
        server = smtplib.SMTP('smtp.gmail.com', 587)
        server.ehlo()
        server.starttls()  # Upgrade connection to secure TLS
        server.ehlo()
        server.login(gmail_user, gmail_app_password)
        server.sendmail(gmail_user, to_email, msg.as_string())
        server.close()
        return True
    except Exception as e:
        print(f"Failed to send email to {to_email} via Gmail SMTP: {str(e)}")
        return False

def is_reminder_sent_today(conn, event_type, item_id):
    try:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT 1 FROM reminder_logs 
            WHERE event_type = %s AND item_id = %s AND DATE(sent_at) = CURRENT_DATE;
        """, (event_type, item_id))
        row = cursor.fetchone()
        cursor.close()
        return row is not None
    except Exception as e:
        print("Error checking reminder_logs:", e)
        return False

def record_reminder_sent(conn, event_type, item_id, email):
    try:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO reminder_logs (event_type, item_id, target_email)
            VALUES (%s, %s, %s);
        """, (event_type, item_id, email))
        conn.commit()
        cursor.close()
    except Exception as e:
        print("Error recording in reminder_logs:", e)

def send_all_reminders(force_send=False):
    """
    Scans the database for hearings and tasks scheduled for tomorrow,
    generates warning messages, logs them, and tries to send them via Gmail.
    Prevents duplicate emails on the same day unless force_send is True.
    """
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    
    # We want events scheduled for exactly tomorrow
    tomorrow = (datetime.date.today() + datetime.timedelta(days=1)).isoformat()
    
    sent_hearings = []
    sent_tasks = []
    
    # 1. Fetch hearings scheduled for tomorrow
    query_hearings = """
        SELECT h.*, c.case_title, c.cnr_number, u.email as attorney_email, u.full_name as attorney_name
        FROM hearings h
        JOIN cases c ON h.case_id = c.case_id
        JOIN users u ON c.lead_attorney_id = u.user_id
        WHERE DATE(h.hearing_date) = %s;
    """
    cursor.execute(query_hearings, (tomorrow,))
    hearings = cursor.fetchall()
    
    # 2. Fetch pending tasks due tomorrow
    query_tasks = """
        SELECT t.*, c.case_title, c.cnr_number,
               COALESCE(u.email, u_lead.email) as attorney_email, 
               COALESCE(u.full_name, u_lead.full_name) as attorney_name
        FROM tasks t
        JOIN cases c ON t.case_id = c.case_id
        LEFT JOIN users u ON t.assigned_to = u.user_id
        LEFT JOIN users u_lead ON c.lead_attorney_id = u_lead.user_id
        WHERE DATE(t.due_date) = %s AND t.status = 'Pending';
    """
    cursor.execute(query_tasks, (tomorrow,))
    tasks = cursor.fetchall()
    
    cursor.close()
    
    log_file_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'reminders_sent.log')
    
    with open(log_file_path, 'a', encoding='utf-8') as log_file:
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        # Process Hearings
        for h in hearings:
            # Check for duplicate dispatch today
            if not force_send and is_reminder_sent_today(conn, 'Hearing', h['hearing_id']):
                print(f"Skipping duplicate hearing reminder for hearing_id {h['hearing_id']} (already sent today).")
                continue

            case_num_info = f"Case #{h['case_id']}"
            if h.get('cnr_number'):
                case_num_info += f" (CNR: {h['cnr_number']})"
            case_display = f"{h['case_title']} [{case_num_info}]"

            email_body = f"""Dear {h['attorney_name']},

This is the reminder that you have a court hearing scheduled tomorrow for the matter: "{h['case_title']}" ({case_num_info}).

Hearing Details:
- Case Name: {h['case_title']}
- Case Number: {case_num_info}
- Date: {h['hearing_date']}
- Purpose/Stage: {h['purpose'] or 'N/A'}

Please ensure all pleadings, briefs, and files are prepared.

Sincerely,
LexManager Automated Reminder Service"""

            subject = f"URGENT: Hearing reminder tomorrow - {case_display}"
            
            # Try to send real email
            real_sent = send_real_email_via_gmail(h['attorney_email'], subject, email_body)
            
            # Record in reminder_logs DB table
            record_reminder_sent(conn, 'Hearing', h['hearing_id'], h['attorney_email'])

            # Log results in reminders_sent.log
            status_tag = "SENT REAL GMAIL" if real_sent else "LOGGED (GMAIL ENV NOT CONFIGURED)"
            log_entry = f"""
=========================================
STATUS: {status_tag}
EMAIL TO: {h['attorney_name']} ({h['attorney_email']})
SUBJECT: {subject}
DATE SENT: {timestamp}

{email_body}
=========================================
"""
            log_file.write(log_entry + "\n")
            
            sent_hearings.append({
                "attorney_email": h['attorney_email'],
                "attorney_name": h['attorney_name'],
                "event_type": "Hearing",
                "title": case_display,
                "detail": h['purpose'] or 'N/A',
                "delivery_status": status_tag
            })
            
        # Process Tasks
        for t in tasks:
            # Check for duplicate dispatch today
            if not force_send and is_reminder_sent_today(conn, 'Task', t['task_id']):
                print(f"Skipping duplicate task reminder for task_id {t['task_id']} (already sent today).")
                continue

            case_num_info = f"Case #{t['case_id']}"
            if t.get('cnr_number'):
                case_num_info += f" (CNR: {t['cnr_number']})"
            case_display = f"{t['case_title']} [{case_num_info}]"

            email_body = f"""Dear {t['attorney_name']},

This is the reminder that a case action item assigned to you is due tomorrow for the matter: "{t['case_title']}" ({case_num_info}).

Task Details:
- Case Name: {t['case_title']}
- Case Number: {case_num_info}
- Action Item: {t['title']}
- Due Date: {t['due_date']}
- Status: {t['status']}

Please mark the task as complete in the portal once done.

Sincerely,
LexManager Automated Reminder Service"""

            subject = f"URGENT: Matter task deadline tomorrow - {t['title']} ({case_display})"
            
            # Try to send real email
            real_sent = send_real_email_via_gmail(t['attorney_email'], subject, email_body)
            
            # Record in reminder_logs DB table
            record_reminder_sent(conn, 'Task', t['task_id'], t['attorney_email'])

            # Log results in reminders_sent.log
            status_tag = "SENT REAL GMAIL" if real_sent else "LOGGED (GMAIL ENV NOT CONFIGURED)"
            log_entry = f"""
=========================================
STATUS: {status_tag}
EMAIL TO: {t['attorney_name']} ({t['attorney_email']})
SUBJECT: {subject}
DATE SENT: {timestamp}

{email_body}
=========================================
"""
            log_file.write(log_entry + "\n")
            
            sent_tasks.append({
                "attorney_email": t['attorney_email'],
                "attorney_name": t['attorney_name'],
                "event_type": "Task",
                "title": t['title'],
                "detail": f"Case: {case_display}",
                "delivery_status": status_tag
            })
            
    conn.close()
    return sent_hearings, sent_tasks

if __name__ == "__main__":
    print("Running LexManager Autogenerated Event Reminder service CLI...")
    h_reminders, t_reminders = send_all_reminders()
    print(f"Completed scanning. Sent {len(h_reminders)} hearing warnings and {len(t_reminders)} task warnings.")
