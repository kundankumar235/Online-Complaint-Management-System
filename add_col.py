import glob
import sqlite3

# फोल्डर की सभी .db फाइलों को चेक करेगा
for db_file in glob.glob("*.db"):
    conn = sqlite3.connect(db_file)
    cursor = conn.cursor()

    # 1. location कॉलम चेक और ऐड करेगा
    try:
        cursor.execute("ALTER TABLE complaints ADD COLUMN location TEXT")
        print(f"Success: location column added to {db_file}")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print(f"Info: {db_file} me location pehle se hai.")
        else:
            print(f"Skipped location in {db_file}: {e}")

    # 2. solved_by कॉलम चेक और ऐड करेगा
    try:
        cursor.execute("ALTER TABLE complaints ADD COLUMN solved_by TEXT")
        print(f"Success: solved_by column added to {db_file}")
    except sqlite3.OperationalError as e:
        if "duplicate column name" in str(e):
            print(f"Info: {db_file} me solved_by pehle se hai.")
        else:
            print(f"Skipped solved_by in {db_file}: {e}")

    conn.commit()
    conn.close()