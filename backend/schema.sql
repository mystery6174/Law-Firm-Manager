-- ========================================================
-- Law Firm Manager - Complete Database Schema (PostgreSQL)
-- ========================================================

-- 1. Users Table
CREATE TABLE IF NOT EXISTS users (
    user_id SERIAL PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255),
    role VARCHAR(100) DEFAULT 'Advocate',
    phone VARCHAR(50),
    approval_status VARCHAR(20) DEFAULT 'Approved',
    reset_token VARCHAR(255),
    reset_token_expires TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 2. Clients Table
CREATE TABLE IF NOT EXISTS clients (
    client_id SERIAL PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL,
    contact_number VARCHAR(50),
    email VARCHAR(255),
    payment_status VARCHAR(50) DEFAULT 'Pending',
    portal_token VARCHAR(64) UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Cases Table
CREATE TABLE IF NOT EXISTS cases (
    case_id SERIAL PRIMARY KEY,
    client_id INT REFERENCES clients(client_id) ON DELETE CASCADE,
    case_title VARCHAR(255) NOT NULL,
    cnr_number VARCHAR(100),
    court_name VARCHAR(255),
    lead_attorney_id INT REFERENCES users(user_id) ON DELETE SET NULL,
    description TEXT,
    current_stage VARCHAR(100) DEFAULT 'Filing Stage',
    payment_status VARCHAR(50) DEFAULT 'Pending',
    opposing_counsel_name VARCHAR(255),
    opposing_counsel_phone VARCHAR(50),
    opposing_counsel_email VARCHAR(255),
    opposing_counsel_firm VARCHAR(255),
    opposing_notes TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Hearings Table
CREATE TABLE IF NOT EXISTS hearings (
    hearing_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    hearing_date DATE NOT NULL,
    purpose VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Tasks Table
CREATE TABLE IF NOT EXISTS tasks (
    task_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    assigned_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    assigned_to INT REFERENCES users(user_id) ON DELETE SET NULL,
    title VARCHAR(255) NOT NULL,
    due_date DATE,
    status VARCHAR(50) DEFAULT 'Pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 6. Case Notes Table
CREATE TABLE IF NOT EXISTS case_notes (
    note_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    note_text TEXT NOT NULL,
    created_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    is_internal BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 7. Case Files Table
CREATE TABLE IF NOT EXISTS case_files (
    file_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    file_name VARCHAR(255) NOT NULL,
    file_path VARCHAR(500) NOT NULL,
    file_type VARCHAR(50) NOT NULL,
    category VARCHAR(100) DEFAULT 'General',
    uploaded_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 8. Case Billing Table
CREATE TABLE IF NOT EXISTS case_billing (
    billing_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    rate NUMERIC(10, 2) NOT NULL,
    hours NUMERIC(5, 2) NOT NULL DEFAULT 1.0,
    billed_by INT REFERENCES users(user_id) ON DELETE SET NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 9. Case Expenses Table
CREATE TABLE IF NOT EXISTS case_expenses (
    expense_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    description TEXT NOT NULL,
    amount NUMERIC(10, 2) NOT NULL,
    incurred_date DATE DEFAULT CURRENT_DATE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 10. Case Strategies Table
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

-- 11. Case Precedents Table
CREATE TABLE IF NOT EXISTS case_precedents (
    precedent_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    title VARCHAR(255) NOT NULL,
    citation VARCHAR(255),
    court VARCHAR(150),
    ratio_decidendi TEXT,
    relevance TEXT,
    favorability VARCHAR(50) DEFAULT 'Favorable',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 12. Case Chronology Table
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

-- 13. Case Witnesses Table
CREATE TABLE IF NOT EXISTS case_witnesses (
    witness_id SERIAL PRIMARY KEY,
    case_id INT REFERENCES cases(case_id) ON DELETE CASCADE,
    witness_name VARCHAR(200) NOT NULL,
    witness_type VARCHAR(50) DEFAULT 'Prosecution',
    key_testimony TEXT,
    cross_examination_questions TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 14. Legal Notices Table
CREATE TABLE IF NOT EXISTS legal_notices (
    notice_id SERIAL PRIMARY KEY,
    client_name VARCHAR(255) NOT NULL,
    respondent_name VARCHAR(255) NOT NULL,
    notice_date DATE NOT NULL,
    tracking_number VARCHAR(100),
    document_filename VARCHAR(255),
    document_original_name VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 15. Landmark Precedents Table
CREATE TABLE IF NOT EXISTS landmark_precedents (
    landmark_id SERIAL PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    citation VARCHAR(255) NOT NULL,
    court VARCHAR(150) NOT NULL,
    judges VARCHAR(255),
    year INT,
    category VARCHAR(100),
    act_section VARCHAR(255),
    ratio_decidendi TEXT NOT NULL,
    summary TEXT,
    official_url TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 16. Reminder Logs Table
CREATE TABLE IF NOT EXISTS reminder_logs (
    reminder_id SERIAL PRIMARY KEY,
    event_type VARCHAR(20) NOT NULL,
    item_id INT NOT NULL,
    target_email VARCHAR(255) NOT NULL,
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Indexes for performance
CREATE INDEX IF NOT EXISTS idx_users_email ON users(LOWER(email));
CREATE INDEX IF NOT EXISTS idx_cases_client_id ON cases(client_id);
CREATE INDEX IF NOT EXISTS idx_cases_lead_attorney ON cases(lead_attorney_id);
CREATE INDEX IF NOT EXISTS idx_hearings_case_id ON hearings(case_id);
CREATE INDEX IF NOT EXISTS idx_hearings_date ON hearings(hearing_date);
CREATE INDEX IF NOT EXISTS idx_tasks_case_id ON tasks(case_id);
CREATE INDEX IF NOT EXISTS idx_tasks_due_date ON tasks(due_date);
CREATE INDEX IF NOT EXISTS idx_case_notes_case_id ON case_notes(case_id);
CREATE INDEX IF NOT EXISTS idx_case_files_case_id ON case_files(case_id);

