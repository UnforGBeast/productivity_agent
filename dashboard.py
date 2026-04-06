import streamlit as st
import psycopg2
from psycopg2.extras import RealDictCursor
import os
from datetime import datetime

# 1. DRAW THE UI FIRST
st.set_page_config(page_title="Productivity OS", layout="wide")
st.title("⚡ My Second Brain")


# 2. DEFINE CONNECTION (With Timeout!)
def get_db_connection():
    return psycopg2.connect(
        host="YOUR_HOST",
        user="postgres",
        password="YOUR_ACTUAL_PASSWORD",
        dbname="postgres",
        connect_timeout=3
    )


# 3. FETCH WITH SPINNER & ERROR HANDLING
tasks, schedule, notes = [], [], []  # Fallback empty arrays
db_error = None

with st.spinner("Connecting to AlloyDB..."):
    try:
        conn = get_db_connection()
        cur = conn.cursor(cursor_factory=RealDictCursor)
        today = datetime.now().strftime('%Y-%m-%d')

        cur.execute("SELECT title FROM tasks WHERE status != 'completed' LIMIT 5")
        tasks = cur.fetchall()

        cur.execute("SELECT title, start_time FROM calendar_events WHERE start_time::date = %s ORDER BY start_time",
                    (today,))
        schedule = cur.fetchall()

        cur.execute("SELECT title, tags FROM knowledge_base ORDER BY created_at DESC LIMIT 3")
        notes = cur.fetchall()

        cur.close()
        conn.close()
    except Exception as e:
        db_error = str(e)

# 4. SHOW ERROR OR RENDER DATA
if db_error:
    st.error(f"Database Connection Failed: {db_error}")
    st.info("Are you running the AlloyDB Auth Proxy locally?")
else:
    # --- UI LAYOUT ---
    col1, col2 = st.columns(2)

    with col1:
        st.header("📅 Today's Schedule")
        if not schedule:
            st.info("Calendar is clear!")
        for event in schedule:
            st.markdown(f"**{event['start_time'].strftime('%H:%M')}** - {event['title']}")

        st.header("🧠 Knowledge Vault")
        for note in notes:
            st.caption(f"Tags: {note['tags']}")
            st.info(note['title'])

    with col2:
        st.header("✅ Pending Tasks")
        if not tasks:
            st.success("All caught up!")
        for task in tasks:
            st.checkbox(task['title'])

    st.button("🔄 Refresh Data")
    # (Keep your existing col1 and col2 rendering logic here)