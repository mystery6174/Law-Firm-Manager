import psycopg2
import os

DB_HOST = os.environ.get('DB_HOST', "127.0.0.1")
DB_PORT = os.environ.get('DB_PORT', "5433")
DB_NAME = os.environ.get('DB_NAME', "law_firm_db")
DB_USER = os.environ.get('DB_USER', "postgres")
DB_PASS = os.environ.get('DB_PASS', "root123")
DATABASE_URL = os.environ.get('DATABASE_URL')

bulk_precedents = [
        # CYBER CRIME & IT ACT
        (
            "Shreya Singhal v. Union of India",
            "(2015) 5 SCC 1",
            "Supreme Court of India",
            "Justice J. Chelameswar, Justice Rohinton Fali Nariman",
            2015,
            "Cyber Crime / IT Act",
            "IT Act 2000 Sec 66A, Sec 69A, Sec 79, Constitution Art 19(1)(a)",
            "Section 66A of the Information Technology Act 2000 struck down in its entirety as unconstitutionally vague and overbroad. Online speech cannot be criminalized merely for causing annoyance or inconvenience.",
            "Historic Constitution Bench ruling upholding freedom of speech on the Internet and invalidating arbitrary cyber police arrests.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "State of Tamil Nadu v. Suhas Katti",
            "2004 CC No. 4680/2004",
            "Chief Metropolitan Magistrate, Chennai",
            "Metropolitan Magistrate Chennai",
            2004,
            "Cyber Crime / IT Act",
            "IT Act 2000 Sec 67, IPC Sec 469, 509",
            "First conviction in India under Section 67 IT Act for posting defamatory and sexually explicit messages in Yahoo groups. Electronic IP logs and ISP evidence held conclusive.",
            "Pioneer Indian cyber crime precedent establishing electronic trail and ISP log verification standards in cyber harassment cases.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Avnish Bajaj v. State (NCT of Delhi) [Baazee.com Case]",
            "(2005) 3 CompLJ 364 Del",
            "High Court of Delhi",
            "Justice Vikramajit Sen",
            2005,
            "Cyber Crime / IT Act",
            "IT Act 2000 Sec 67, Sec 79, IPC Sec 292",
            "Managing Director of online marketplace Baazee.com granted bail. Strict liability of corporate directors distinguished from intermediary criminal liability under Sec 67 IT Act.",
            "Landmark High Court decision leading to the 2008 Amendment of Section 79 IT Act defining Intermediary Safe Harbor protection.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Google India Pvt Ltd v. Visaka Industries",
            "(2020) 4 SCC 162",
            "Supreme Court of India",
            "Justice R. Banumathi, Justice A.S. Bopanna",
            2020,
            "Cyber Crime / IT Act",
            "IT Act 2000 Sec 79, IPC Sec 499, 500",
            "Intermediaries cannot claim blanket immunity under Section 79 IT Act if they fail to remove defamatory online content despite receiving actual knowledge or court orders.",
            "Supreme Court ruling on Internet search engine liability and take-down compliance standards in online defamation.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "R.S. Chaudhary v. State of Maharashtra",
            "2021 CriLJ 1450 (Bom)",
            "High Court of Bombay",
            "Justice S.S. Shinde, Justice Manish Pitale",
            2021,
            "Cyber Crime / IT Act",
            "IT Act 2000 Sec 43, Sec 66, IPC Sec 420, 379",
            "Unauthorized downloading and exfiltration of corporate confidential data from cloud servers constitutes cyber theft under Sec 43 & 66 IT Act. Section 420 IPC applies to fraudulent online inducement.",
            "Bombay High Court precedent on corporate data theft, server log forensics, and criminal breach of trust in IT infrastructure.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),

        # DIGITAL & ELECTRONIC EVIDENCE
        (
            "Arjun Panditrao Khotkar v. Kailash Kushanrao Gorantyal",
            "(2020) 7 SCC 1",
            "Supreme Court of India",
            "Justice R.F. Nariman, Justice S. Ravindra Bhat, Justice V. Ramasubramanian",
            2020,
            "Digital Evidence",
            "Indian Evidence Act Sec 65B(4), BSA Sec 63",
            "Reaffirmed that Section 65B(4) certificate is a condition precedent to the admissibility of secondary electronic evidence. Production of original electronic device dispenses with Sec 65B certificate.",
            "Three-judge bench ruling confirming the mandatory nature of Sec 65B certification for CCTV, mobile phone recordings, and emails.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Anvar P.V. v. P.K. Basheer & Ors.",
            "(2014) 10 SCC 473",
            "Supreme Court of India",
            "Justice R.M. Lodha, Justice Kurian Joseph, Justice R.F. Nariman",
            2014,
            "Digital Evidence",
            "Indian Evidence Act Sec 65A, 65B",
            "Electronic records produced as secondary evidence require a mandatory certificate under Section 65B(4). General provisions of oral or secondary evidence under Sec 63 & 65 yield to special provisions of Sec 65B.",
            "Landmark authority governing electronic and digital evidence admissibility in Indian civil and criminal trials.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "State (NCT of Delhi) v. Navjot Sandhu [Parliament Attack Case]",
            "(2005) 11 SCC 600",
            "Supreme Court of India",
            "Justice P. Venkatarama Reddi, Justice P.P. Naolekar",
            2005,
            "Digital Evidence",
            "Indian Evidence Act Sec 63, 65B, IPC Sec 121, 120B",
            "Call Detail Records (CDRs) and cellular tower location logs provided by telecom operators held admissible. Admissibility of electronic printouts analyzed.",
            "Historic Supreme Court judgment establishing reliance on telecom tower location data and call logs in conspiracy trials.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Amritha v. State of Kerala",
            "2023 LiveLaw (Ker) 412",
            "High Court of Kerala",
            "Justice Bechu Kurian Thomas",
            2023,
            "Digital Evidence",
            "Indian Evidence Act Sec 65B, IPC Sec 354D, 509",
            "WhatsApp chat screenshots and social media messages are electronic records. To be admitted in evidence, Sec 65B certificate from device holder or forensic analyst is mandatory.",
            "Kerala High Court guidelines on evidentiary weight of mobile messaging application chats in criminal trials.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),

        # CHEQUE BOUNCE & NI ACT SEC 138
        (
            "Damodar S. Prabhu v. Sayed Babalal H.",
            "(2010) 5 SCC 663",
            "Supreme Court of India",
            "Justice K.G. Balakrishnan, Justice P. Sathasivam, Justice J.M. Panchal",
            2010,
            "Cheque Bounce / NI Act",
            "Negotiable Instruments Act Sec 138, Sec 147",
            "Offenses under Section 138 NI Act are primary commercial disputes and compoundable. Imposed graduated scale of costs (10%, 15%, 20%) depending on the stage of trial or appeal at which compounding takes place.",
            "Key Supreme Court decision providing cost guidelines for compounding cheque dishonour cases at trial, High Court, and SC stages.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Dashrath Rupsingh Rathod v. State of Maharashtra",
            "(2014) 9 SCC 129",
            "Supreme Court of India",
            "Justice T.S. Thakur, Justice Vikramajit Sen, Justice C. Nagappan",
            2014,
            "Cheque Bounce / NI Act",
            "Negotiable Instruments Act Sec 138, CrPC Sec 177",
            "Territorial jurisdiction for filing Section 138 complaint lies restrictedly where cheque is dishonored by the drawee bank branch.",
            "Landmark SC bench decision which prompted Parliament to amend Section 142(2) NI Act to protect cheque payee jurisdiction.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "P. Mohanraj & Ors. v. Shah Brothers ISPAT Pvt Ltd",
            "(2021) 6 SCC 258",
            "Supreme Court of India",
            "Justice R.F. Nariman, Justice Navin Sinha, Justice K.M. Joseph",
            2021,
            "Cheque Bounce / Commercial",
            "NI Act Sec 138, Insolvency and Bankruptcy Code (IBC) Sec 14",
            "Moratorium declared under Section 14 IBC covers Section 138 NI Act criminal proceedings against the corporate debtor. Natural person directors remain liable.",
            "Supreme Court harmonizing Insolvency Bankruptcy Code moratorium with Negotiable Instruments Act criminal liability.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "SMS Pharmaceuticals Ltd v. Neeta Bhalla",
            "(2005) 8 SCC 89",
            "Supreme Court of India",
            "Justice Y.K. Sabharwal, Justice C.K. Thakker, Justice P.K. Balasubramanyan",
            2005,
            "Cheque Bounce / NI Act",
            "Negotiable Instruments Act Sec 138, Sec 141",
            "To fasten vicarious criminal liability on directors under Sec 141 NI Act, specific averments showing director was in charge of and responsible for conduct of business at time of offense are mandatory.",
            "Constitution Bench authority on director liability requirements in cheque bounce complaint petitions.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),

        # BAIL & CRIMINAL PROCEDURE
        (
            "Satender Kumar Antil v. CBI & Anr.",
            "(2022) 10 SCC 51",
            "Supreme Court of India",
            "Justice Sanjay Kishan Kaul, Justice M.M. Sundresh",
            2022,
            "Bail Jurisprudence",
            "CrPC Sec 437, 438, 439 / BNSS Sec 480, 482, 483",
            "Bail is the rule and jail is an exception. Categorized offenses into Category A, B, C, and D for streamlining bail applications and reducing undertrial incarceration.",
            "Comprehensive directives on timely disposal of bail applications and strict adherence to personal liberty protections.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Arnesh Kumar v. State of Bihar",
            "(2014) 8 SCC 273",
            "Supreme Court of India",
            "Justice C.K. Prasad, Justice Pinaki Chandra Ghose",
            2014,
            "Bail / Criminal",
            "CrPC Sec 41, 41A / BNSS Sec 35, IPC Sec 498A",
            "Arrest should not be automatic in offenses punishable with imprisonment up to 7 years. Police must satisfy conditions under Sec 41 CrPC and issue notice of appearance under Sec 41A.",
            "Landmark ruling laying down mandatory guidelines for police before arresting accused in matrimonial disputes and minor criminal offenses.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Sushila Aggarwal v. State (NCT of Delhi)",
            "(2020) 5 SCC 1",
            "Supreme Court of India",
            "Justice Arun Mishra, Justice Indira Banerjee, Justice Vineet Saran, Justice M.R. Shah, Justice S. Ravindra Bhat",
            2020,
            "Bail / Anticipatory Bail",
            "CrPC Sec 438 / BNSS Sec 482",
            "Anticipatory bail granted under Section 438 CrPC does not automatically expire upon filing of charge-sheet or framing of charges. It can continue till trial completion.",
            "5-Judge Constitution Bench decision settling the duration and operating boundary of anticipatory bail in India.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Lalita Kumari v. Govt. of U.P.",
            "(2014) 2 SCC 1",
            "Supreme Court of India",
            "Justice P. Sathasivam, Justice B.S. Chauhan, Justice Ranjan Gogoi, Justice S.A. Bobde, Justice M.Y. Eqbal",
            2013,
            "Criminal Procedure / FIR",
            "CrPC Sec 154 / BNSS Sec 173",
            "Registration of FIR is mandatory under Section 154 CrPC if information discloses commission of a cognizable offense. Preliminary inquiry permissible only in specified cases.",
            "Constitution Bench judgment establishing mandatory FIR registration guidelines for police officers across India.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),

        # CIVIL, PROPERTY & SPECIFIC RELIEF
        (
            "Suraj Lamp & Industries Pvt Ltd v. State of Haryana",
            "(2012) 1 SCC 656",
            "Supreme Court of India",
            "Justice R.V. Raveendran, Justice A.K. Patnaik, Justice H.L. Gokhale",
            2012,
            "Civil / Property Law",
            "Transfer of Property Act Sec 54, Registration Act Sec 17",
            "Immovable property can be legally transferred only by a registered deed of conveyance. Transfer of title via Power of Attorney (GPA), Agreement to Sell (SA), or Will is invalid in law.",
            "Landmark Supreme Court decision abolishing GPA sale transactions and regulating real estate property conveyancing.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Anathula Sudhakar v. P. Buchi Reddy",
            "(2008) 4 SCC 594",
            "Supreme Court of India",
            "Justice R.V. Raveendran, Justice Lokeshwar Singh Panta",
            2008,
            "Civil / Property Law",
            "Specific Relief Act Sec 34, Sec 37, 38",
            "Where plaintiff is in lawful possession and defendant clouding title, suit for injunction lies. Where title is under cloud and plaintiff out of possession, suit for declaration and possession mandatory.",
            "Authoritative Supreme Court guidance on maintaining civil property suits for injunction vs declaration of title.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),

        # FAMILY & MATRIMONIAL
        (
            "Rajnesh v. Neha & Anr.",
            "(2021) 2 SCC 324",
            "Supreme Court of India",
            "Justice Indu Malhotra, Justice R. Subhash Reddy",
            2020,
            "Family / Maintenance",
            "CrPC Sec 125, DV Act Sec 12, HMA Sec 24",
            "Laid down uniform guidelines for granting interim maintenance. Both parties must mandatorily file Income and Assets Disclosure Affidavits.",
            "Supreme Court landmark framing comprehensive national guidelines for quantifying maintenance across all family law statutes.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        ),
        (
            "Vineeta Sharma v. Rakesh Sharma",
            "(2020) 9 SCC 1",
            "Supreme Court of India",
            "Justice Arun Mishra, Justice S. Abdul Nazeer, Justice M.R. Shah",
            2020,
            "Family / Property Law",
            "Hindu Succession Act Sec 6 (2005 Amendment)",
            "Daughters have equal coparcenary rights in Hindu Undivided Family (HUF) ancestral property by birth, irrespective of whether father was alive on date of 2005 Amendment.",
            "Historic 3-Judge Bench ruling guaranteeing equal ancestral property inheritance rights for women under Hindu Law.",
            "https://judgments.ecourts.gov.in/pdfsearch/index.php"
        )
]

def migrate_bulk():
    print("Starting bulk seeding of comprehensive Indian Legal Precedents...")
    if DATABASE_URL:
        conn = psycopg2.connect(DATABASE_URL)
    else:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASS
        )
    cursor = conn.cursor()

    # Ensure table exists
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

    inserted_count = 0
    for p in bulk_precedents:
        # Check if title already exists to avoid duplicates
        cursor.execute("SELECT landmark_id FROM landmark_precedents WHERE title = %s;", (p[0],))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO landmark_precedents (title, citation, court, judges, year, category, act_section, ratio_decidendi, summary, official_url)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """, p)
            inserted_count += 1

    conn.commit()
    cursor.close()
    conn.close()
    print(f"Bulk ingestion complete! Successfully added {inserted_count} new landmark precedents into law_firm_db.")

if __name__ == '__main__':
    migrate_bulk()
