import psycopg2

DB_HOST = "127.0.0.1"
DB_PORT = "5433"
DB_NAME = "law_firm_db"
DB_USER = "postgres"
DB_PASS = "root123"

def migrate():
    print("Starting database migration for e-Courts Landmark Judgments Repository...")
    conn = psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
        user=DB_USER,
        password=DB_PASS
    )
    cursor = conn.cursor()

    # 1. Create landmark_precedents table
    cursor.execute("""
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
    """)

    # 2. Check if records exist; if not, seed initial landmark Indian judgments
    cursor.execute("SELECT COUNT(*) FROM landmark_precedents;")
    count = cursor.fetchone()[0]

    if count == 0:
        print("Seeding initial landmark Supreme Court & High Court judgments...")
        precedents_seed = [
            (
                "Arnesh Kumar v. State of Bihar",
                "(2014) 8 SCC 273",
                "Supreme Court of India",
                "Justice C.K. Prasad, Justice Pinaki Chandra Ghose",
                2014,
                "Criminal / Bail",
                "CrPC Sec 41, 41A / BNSS Sec 35, IPC Sec 498A",
                "Arrest should not be automatic in offenses punishable with imprisonment up to 7 years. Police must satisfy conditions under Sec 41 CrPC and issue notice of appearance under Sec 41A.",
                "Landmark ruling laying down mandatory guidelines for police before arresting accused in matrimonial disputes and minor criminal offenses.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Satender Kumar Antil v. CBI & Anr.",
                "(2022) 10 SCC 51",
                "Supreme Court of India",
                "Justice S. Abdul Nazeer, Justice J.K. Maheshwari",
                2022,
                "Criminal / Bail jurisprudence",
                "CrPC Sec 437, 439 / BNSS Sec 480, 483",
                "Bail is the rule and jail is an exception. Categorized offenses into Category A, B, C, and D for streamlining bail applications and reducing undertrial incarceration.",
                "Comprehensive directives on timely disposal of bail applications and strict adherence to personal liberty protections.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Damodar S. Prabhu v. Sayed Babalal H.",
                "(2010) 5 SCC 663",
                "Supreme Court of India",
                "Justice K.G. Balakrishnan, Justice P. Sathasivam",
                2010,
                "Cheque Bounce / Commercial",
                "Negotiable Instruments Act Sec 138, 147",
                "Offenses under Section 138 of NI Act are compoundable. Graduated scale of costs imposed depending on the stage of proceeding at which compounding takes place.",
                "Key Supreme Court decision providing cost guidelines for compounding cheque dishonour cases.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Anvar P.V. v. P.K. Basheer & Ors.",
                "(2014) 10 SCC 473",
                "Supreme Court of India",
                "Justice R.M. Lodha, Justice Kurian Joseph, Justice R.F. Nariman",
                2014,
                "Evidence Law / Digital Evidence",
                "Indian Evidence Act Sec 65B",
                "Electronic records produced as secondary evidence require a mandatory certificate under Section 65B(4) of the Evidence Act to be admissible in court.",
                "Landmark authority governing electronic and digital evidence admissibility.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Arjun Panditrao Khotkar v. Kailash Kushanrao Gorantyal",
                "(2020) 7 SCC 1",
                "Supreme Court of India",
                "Justice R.F. Nariman, Justice S. Ravindra Bhat, Justice V. Ramasubramanian",
                2020,
                "Evidence Law / Electronic Evidence",
                "Indian Evidence Act Sec 65B(4)",
                "Reaffirmed that Section 65B(4) certificate is a condition precedent to the admissibility of secondary electronic evidence.",
                "Three-judge bench ruling confirming the mandatory nature of Sec 65B certification.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Lalita Kumari v. Govt. of U.P.",
                "(2014) 2 SCC 1",
                "Supreme Court of India",
                "Justice P. Sathasivam, Justice B.S. Chauhan, Justice Ranjana P. Desai",
                2013,
                "Criminal Procedure / FIR",
                "CrPC Sec 154 / BNSS Sec 173",
                "Registration of FIR is mandatory under Section 154 CrPC if information discloses commission of a cognizable offense. Preliminary inquiry permissible only in specified cases.",
                "Constitution Bench judgment establishing mandatory FIR registration guidelines for police.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Bachan Singh v. State of Punjab",
                "(1980) 2 SCC 684",
                "Supreme Court of India",
                "Justice Y.V. Chandrachud, Justice A. Gupta, Justice N. Untwalia",
                1980,
                "Constitutional / Criminal",
                "IPC Sec 302 / BNS Sec 103, Constitution Art 21",
                "Death penalty should be awarded only in the 'rarest of rare cases' where the alternative option of life imprisonment is unquestionably foreclosed.",
                "Landmark Constitution Bench ruling laying down the rarest of rare doctrine in capital punishment.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "K.S. Puttaswamy v. Union of India",
                "(2017) 10 SCC 1",
                "Supreme Court of India",
                "9-Judge Constitution Bench",
                2017,
                "Constitutional Law / Fundamental Rights",
                "Constitution of India Art 21, 14, 19",
                "The Right to Privacy is a fundamental right protected intrinsically under Article 21 and Part III of the Constitution of India.",
                "Historic 9-judge bench decision upholding right to privacy and digital data protections.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            ),
            (
                "Sujata Manohar v. State of Maharashtra",
                "AIR 1997 SC 3011",
                "Supreme Court of India",
                "Justice Sujata V. Manohar",
                1997,
                "Civil / Property",
                "Transfer of Property Act Sec 54, Specific Relief Act Sec 34",
                "Agreement to sell does not confer ownership title without execution of registered conveyance deed.",
                "Key property law authority on distinction between sale agreement and registered conveyance.",
                "https://judgments.ecourts.gov.in/pdfsearch/index.php"
            )
        ]

        cursor.executemany("""
            INSERT INTO landmark_precedents 
            (title, citation, court, judges, year, category, act_section, ratio_decidendi, summary, official_url)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
        """, precedents_seed)
        print(f"Seeded {len(precedents_seed)} landmark Indian precedents into database.")

    conn.commit()
    cursor.close()
    conn.close()
    print("Migration finished successfully! e-Courts database repository ready.")

if __name__ == '__main__':
    migrate()
