# database.py
import sqlite3
from pathlib import Path
import calendar

db_path = Path("barn_schedule.db")


def get_connection():
    conn = sqlite3.connect(db_path, timeout=5)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 3000")
    return conn


def initialize_database():
    conn = get_connection()
    cur = conn.cursor()

    # ------------------------------------------------------------
    # Detect existing tables
    # ------------------------------------------------------------
    cur.execute("SELECT name FROM sqlite_master WHERE type='table'")
    existing_tables = {row[0] for row in cur.fetchall()}

    needs_migration = False

    # ------------------------------------------------------------
    # Only check foreign keys if ALL tables exist
    # ------------------------------------------------------------
    if {"staff", "availability", "schedule"} <= existing_tables:
        cur.execute("PRAGMA foreign_key_list(availability)")
        availability_fk = cur.fetchall()

        cur.execute("PRAGMA foreign_key_list(schedule)")
        schedule_fk = cur.fetchall()

        if not any("CASCADE" in str(row) for row in availability_fk):
            needs_migration = True
        if not any("CASCADE" in str(row) for row in schedule_fk):
            needs_migration = True

    # ------------------------------------------------------------
    # MIGRATION PATH
    # ------------------------------------------------------------
    if needs_migration:
        print("Running automatic DB migration...")

        cur.execute("ALTER TABLE staff RENAME TO staff_old")
        cur.execute("ALTER TABLE availability RENAME TO availability_old")
        cur.execute("ALTER TABLE schedule RENAME TO schedule_old")

        # Recreate tables
        cur.execute("""
            CREATE TABLE staff (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                fixed_weekdays INTEGER DEFAULT 0,
                fixed_weekends INTEGER DEFAULT 0,
                fixed_morning INTEGER DEFAULT 0,
                fixed_afternoon INTEGER DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                monday INTEGER DEFAULT 0,
                tuesday INTEGER DEFAULT 0,
                wednesday INTEGER DEFAULT 0,
                thursday INTEGER DEFAULT 0,
                friday INTEGER DEFAULT 0,
                saturday INTEGER DEFAULT 0,
                sunday INTEGER DEFAULT 0,
                fixed_schedule INTEGER DEFAULT 0,
                position INTEGER DEFAULT 2,
                essential_month INTEGER DEFAULT 0
            );
        """)

        cur.execute("""
            CREATE TABLE availability (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                staff_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                code TEXT NOT NULL,
                essential_day INTEGER DEFAULT 0,
                UNIQUE(staff_id, date),
                FOREIGN KEY (staff_id) REFERENCES staff(id) ON DELETE CASCADE
            );
        """)

        cur.execute("""
            CREATE TABLE schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                morning_staff1 INTEGER,
                morning_staff2 INTEGER,
                morning_staff3 INTEGER,
                afternoon_staff1 INTEGER,
                afternoon_staff2 INTEGER,
                afternoon_staff3 INTEGER,
                FOREIGN KEY (morning_staff1) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (morning_staff2) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (morning_staff3) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (afternoon_staff1) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (afternoon_staff2) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (afternoon_staff3) REFERENCES staff(id) ON DELETE CASCADE
            );
        """)

        # Copy data
        cur.execute("INSERT INTO staff SELECT * FROM staff_old")
        cur.execute("""
            INSERT INTO availability (staff_id, date, code, essential_day)
            SELECT staff_id, date, code, essential_day FROM availability_old
        """)
        cur.execute("""
            INSERT INTO schedule (date, morning_staff1, morning_staff2, morning_staff3,
                                  afternoon_staff1, afternoon_staff2, afternoon_staff3)
            SELECT date, morning_staff1, morning_staff2, morning_staff3,
                   afternoon_staff1, afternoon_staff2, afternoon_staff3
            FROM schedule_old
        """)

        # Drop old tables
        cur.execute("DROP TABLE staff_old")
        cur.execute("DROP TABLE availability_old")
        cur.execute("DROP TABLE schedule_old")

        conn.commit()
        print("Migration complete.")

    # ------------------------------------------------------------
    # FRESH DB OR NO MIGRATION NEEDED → CREATE TABLES
    # ------------------------------------------------------------
    else:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS staff (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                fixed_weekdays INTEGER DEFAULT 0,
                fixed_weekends INTEGER DEFAULT 0,
                fixed_morning INTEGER DEFAULT 0,
                fixed_afternoon INTEGER DEFAULT 0,
                active INTEGER NOT NULL DEFAULT 1,
                monday INTEGER DEFAULT 0,
                tuesday INTEGER DEFAULT 0,
                wednesday INTEGER DEFAULT 0,
                thursday INTEGER DEFAULT 0,
                friday INTEGER DEFAULT 0,
                saturday INTEGER DEFAULT 0,
                sunday INTEGER DEFAULT 0,
                fixed_schedule INTEGER DEFAULT 0,
                position INTEGER DEFAULT 2,
                essential_month INTEGER DEFAULT 0
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS availability (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                staff_id INTEGER NOT NULL,
                date TEXT NOT NULL,
                code TEXT NOT NULL,
                essential_day INTEGER DEFAULT 0,
                UNIQUE(staff_id, date),
                FOREIGN KEY (staff_id) REFERENCES staff(id) ON DELETE CASCADE
            );
        """)

        cur.execute("""
            CREATE TABLE IF NOT EXISTS schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                morning_staff1 INTEGER,
                morning_staff2 INTEGER,
                morning_staff3 INTEGER,
                afternoon_staff1 INTEGER,
                afternoon_staff2 INTEGER,
                afternoon_staff3 INTEGER,
                FOREIGN KEY (morning_staff1) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (morning_staff2) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (morning_staff3) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (afternoon_staff1) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (afternoon_staff2) REFERENCES staff(id) ON DELETE CASCADE,
                FOREIGN KEY (afternoon_staff3) REFERENCES staff(id) ON DELETE CASCADE
            );
        """)

        conn.commit()

    conn.close()

# -------------------------
# STAFF MANAGEMENT
# -------------------------

def add_staff(
    name,
    fixed_weekdays=False,
    fixed_weekends=False,
    fixed_morning=False,
    fixed_afternoon=False,
    active=True,
    monday=False,
    tuesday=False,
    wednesday=False,
    thursday=False,
    friday=False,
    saturday=False,
    sunday=False,
    fixed_schedule=False,
    position=2,
    essential_month=False,
):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO staff (
            name,
            fixed_weekdays,
            fixed_weekends,
            fixed_morning,
            fixed_afternoon,
            active,
            monday,
            tuesday,
            wednesday,
            thursday,
            friday,
            saturday,
            sunday,
            fixed_schedule,
            position,
            essential_month
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        name,
        int(fixed_weekdays),
        int(fixed_weekends),
        int(fixed_morning),
        int(fixed_afternoon),
        int(active),
        int(monday),
        int(tuesday),
        int(wednesday),
        int(thursday),
        int(friday),
        int(saturday),
        int(sunday),
        int(fixed_schedule),
        int(position),
        int(essential_month),
    ))
    conn.commit()
    conn.close()


def update_staff(
    staff_id,
    name=None,
    fixed_weekdays=None,
    fixed_weekends=None,
    fixed_morning=None,
    fixed_afternoon=None,
    active=None,
    monday=None,
    tuesday=None,
    wednesday=None,
    thursday=None,
    friday=None,
    saturday=None,
    sunday=None,
    fixed_schedule=None,
    position=None,
    essential_month=None,
):
    conn = get_connection()
    cur = conn.cursor()
    fields = []
    values = []

    def add(field, value):
        if value is not None:
            fields.append(f"{field} = ?")
            values.append(int(value) if isinstance(value, bool) else value)

    add("name", name)
    add("fixed_weekdays", fixed_weekdays)
    add("fixed_weekends", fixed_weekends)
    add("fixed_morning", fixed_morning)
    add("fixed_afternoon", fixed_afternoon)
    add("active", active)
    add("monday", monday)
    add("tuesday", tuesday)
    add("wednesday", wednesday)
    add("thursday", thursday)
    add("friday", friday)
    add("saturday", saturday)
    add("sunday", sunday)
    add("fixed_schedule", fixed_schedule)
    add("position", position)
    add("essential_month", essential_month)

    if fields:
        query = f"UPDATE staff SET {', '.join(fields)} WHERE id = ?"
        values.append(staff_id)
        cur.execute(query, tuple(values))
        conn.commit()

    conn.close()


def get_all_staff():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT
            id,
            name,
            fixed_weekdays,
            fixed_weekends,
            fixed_morning,
            fixed_afternoon,
            active,
            monday,
            tuesday,
            wednesday,
            thursday,
            friday,
            saturday,
            sunday,
            fixed_schedule,
            position,
            essential_month
        FROM staff
        ORDER BY name
    """)
    rows = cur.fetchall()
    conn.close()
    return rows


def delete_staff(staff_id):
    conn = get_connection()
    cur = conn.cursor()
    try:
        cur.execute("DELETE FROM staff WHERE id = ?", (staff_id,))
        conn.commit()
    finally:
        cur.close()
        conn.close()


# -------------------------
# AVAILABILITY MANAGEMENT
# -------------------------

def set_availability(staff_id, date, code, essential_day=False):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO availability (staff_id, date, code, essential_day)
        VALUES (?, ?, ?, ?)
        ON CONFLICT(staff_id, date)
        DO UPDATE SET code = excluded.code,
                      essential_day = excluded.essential_day
    """, (staff_id, date, code, int(essential_day)))
    conn.commit()
    cur.close()
    conn.close()


def get_availability(staff_id, date):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT code, essential_day
        FROM availability
        WHERE staff_id = ? AND date = ?
    """, (staff_id, date))
    result = cur.fetchone()
    conn.close()
    if result:
        return result[0], bool(result[1])
    return None, False


def get_availability_for_month(year, month):
    conn = get_connection()
    cur = conn.cursor()
    start_date = f"{year}-{month:02d}-01"
    last_day = calendar.monthrange(year, month)[1]
    end_date = f"{year}-{month:02d}-{last_day:02d}"

    cur.execute("""
        SELECT staff_id, date, code, essential_day
        FROM availability
        WHERE date BETWEEN ? AND ?
    """, (start_date, end_date))

    results = cur.fetchall()
    conn.close()
    return results


# -------------------------
# SCHEDULE MANAGEMENT
# -------------------------

def save_schedule(
    date,
    morning_staff1,
    morning_staff2,
    afternoon_staff1,
    afternoon_staff2,
    morning_staff3=None,
    afternoon_staff3=None,
):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("DELETE FROM schedule WHERE date = ?", (date,))

    cur.execute("""
        INSERT INTO schedule (
            date,
            morning_staff1,
            morning_staff2,
            morning_staff3,
            afternoon_staff1,
            afternoon_staff2,
            afternoon_staff3
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        date,
        morning_staff1,
        morning_staff2,
        morning_staff3,
        afternoon_staff1,
        afternoon_staff2,
        afternoon_staff3,
    ))

    conn.commit()
    conn.close()


def save_schedule_for_day(date, m1_name, m2_name, m3_name, a1_name, a2_name, a3_name):
    conn = get_connection()
    cur = conn.cursor()

    def name_to_id(name):
        if not name:
            return None
        clean = name.split(" (")[0]
        cur.execute("SELECT id FROM staff WHERE name = ?", (clean,))
        row = cur.fetchone()
        return row[0] if row else None

    m1 = name_to_id(m1_name)
    m2 = name_to_id(m2_name)
    m3 = name_to_id(m3_name)
    a1 = name_to_id(a1_name)
    a2 = name_to_id(a2_name)
    a3 = name_to_id(a3_name)

    cur.execute("DELETE FROM schedule WHERE date = ?", (date,))

    cur.execute("""
        INSERT INTO schedule (
            date,
            morning_staff1,
            morning_staff2,
            morning_staff3,
            afternoon_staff1,
            afternoon_staff2,
            afternoon_staff3
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (date, m1, m2, m3, a1, a2, a3))

    conn.commit()
    cur.close()
    conn.close()


def load_schedule_for_month(year: int, month: int):
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            s.id,
            s.date,
            s.morning_staff1,
            sm1.name AS morning_staff1_name,
            s.morning_staff2,
            sm2.name AS morning_staff2_name,
            s.morning_staff3,
            sm3.name AS morning_staff3_name,
            s.afternoon_staff1,
            sa1.name AS afternoon_staff1_name,
            s.afternoon_staff2,
            sa2.name AS afternoon_staff2_name,
            s.afternoon_staff3,
            sa3.name AS afternoon_staff3_name
        FROM schedule s
        LEFT JOIN staff sm1 ON s.morning_staff1 = sm1.id
        LEFT JOIN staff sm2 ON s.morning_staff2 = sm2.id
        LEFT JOIN staff sm3 ON s.morning_staff3 = sm3.id
        LEFT JOIN staff sa1 ON s.afternoon_staff1 = sa1.id
        LEFT JOIN staff sa2 ON s.afternoon_staff2 = sa2.id
        LEFT JOIN staff sa3 ON s.afternoon_staff3 = sa3.id
        WHERE strftime('%Y', s.date) = ? AND strftime('%m', s.date) = ?
        ORDER BY s.date
    """, (str(year), f"{month:02d}"))

    rows = cur.fetchall()
    conn.close()
    return rows