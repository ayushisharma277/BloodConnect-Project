
import sqlite3

def create_database():
    conn = sqlite3.connect("bloodconnect.db")
    cursor = conn.cursor()

    # Users table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT UNIQUE NOT NULL,
        password TEXT NOT NULL,
        blood_group TEXT NOT NULL,
        city TEXT NOT NULL
    )
    """)

    # Add missing user columns
    cursor.execute("PRAGMA table_info(users)")
    columns = [column[1] for column in cursor.fetchall()]

    if "phone" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN phone TEXT")

    if "age" not in columns:
        cursor.execute("ALTER TABLE users ADD COLUMN age INTEGER")

    if "availability" not in columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN availability TEXT DEFAULT 'Available'
        """)

    # Blood requests table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS blood_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL,
        patient_name TEXT NOT NULL,
        blood_group TEXT NOT NULL,
        units INTEGER NOT NULL,
        hospital TEXT NOT NULL,
        city TEXT NOT NULL,
        contact TEXT NOT NULL,
        required_date TEXT NOT NULL,
        is_emergency TEXT DEFAULT 'No',
        status TEXT DEFAULT 'Pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    # Donor Profiles table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS donor_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        blood_group TEXT NOT NULL,
        city TEXT NOT NULL,
        phone TEXT NOT NULL,
        age INTEGER NOT NULL,
        availability TEXT DEFAULT 'Available',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    create_database()
    print("BloodConnect database updated successfully!")
