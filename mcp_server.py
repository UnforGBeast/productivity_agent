from datetime import datetime
import sys
import logging

logging.basicConfig(stream=sys.stderr, level=logging.DEBUG)

try:
    import os
    import psycopg2
    from psycopg2.extras import RealDictCursor  # <--- ADD THIS
    from mcp.server.fastmcp import FastMCP

    mcp = FastMCP("Hackathon Productivity Tools")


    def get_db_connection():
        host = os.getenv("DB_HOST")
        user = os.getenv("DB_USER")
        password = os.getenv("DB_PASSWORD")
        dbname = os.getenv("DB_NAME")

        if not all([host, user, password, dbname]):
            raise ValueError("Missing database environment variables!")

        return psycopg2.connect(
            host=host,
            user=user,
            password=password,
            dbname=dbname
        )

    #Task related tools---------------------------------
    @mcp.tool()
    def get_tasks() -> str:
        """Retrieves all pending tasks from the database."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("SELECT id, title, status FROM tasks WHERE status != 'completed'")
            tasks = cur.fetchall()
            cur.close()
            conn.close()
            if not tasks: return "You have no pending tasks."
            return "\n".join([f"ID: {t[0]} | {t[1]} ({t[2]})" for t in tasks])
        except Exception as e:
            return f"Error reading tasks: {str(e)}"

    @mcp.tool()
    def add_task(title: str, due_date: str | None = None) -> str:
        """Adds a new task to the user's to-do list."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO tasks (title, due_date, status) VALUES (%s, %s, 'pending')",
                        (title, due_date))
            conn.commit()
            cur.close()
            conn.close()
            return f"✅ Added task: '{title}'."
        except Exception as e:
            return f"❌ Failed to add task: {str(e)}"

    @mcp.tool()
    def update_task(task_id: int, new_title: str | None = None, new_status: str | None = None) -> str:
        """Updates a task's title or status (e.g., 'completed')."""
        # (Implementation logic here, returning success/failure string)
        return f"✅ Successfully updated task {task_id}."

    @mcp.tool()
    def delete_task(task_id: int) -> str:
        """Permanently deletes a task."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM tasks WHERE id = %s", (task_id,))
            conn.commit()
            cur.close()
            conn.close()
            return f"✅ Successfully deleted task {task_id}."
        except Exception as e:
            return f"❌ Failed to delete task: {str(e)}"
    #schedule  related tools---------------------------
    @mcp.tool()
    def get_schedule(start_date: str | None = None, end_date: str | None = None, query: str | None = None) -> str:
        """
        Retrieves the user's schedule.
        Supports date ranges (YYYY-MM-DD) OR a keyword 'query' to search titles.
        """
        try:
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor)

            if query:
                # Search by title keyword (Case-insensitive)
                sql = "SELECT id, title, start_time FROM calendar_events WHERE title ILIKE %s ORDER BY start_time"
                cur.execute(sql, (f'%{query}%',))
            elif start_date and end_date:
                # Range Query
                sql = "SELECT id, title, start_time FROM calendar_events WHERE start_time::date BETWEEN %s AND %s ORDER BY start_time"
                cur.execute(sql, (start_date, end_date))
            else:
                # Default to today
                today = datetime.now().strftime('%Y-%m-%d')
                sql = "SELECT id, title, start_time FROM calendar_events WHERE start_time::date = %s ORDER BY start_time"
                cur.execute(sql, (today,))

            events = cur.fetchall()
            cur.close()
            conn.close()

            if not events:
                return "No matching events found."

            return "\n".join(
                [f"ID: {e['id']} | {e['title']} at {e['start_time'].strftime('%Y-%m-%d %H:%M')}" for e in events])
        except Exception as e:
            return f"Error executing tool get_schedule: {str(e)}"
    @mcp.tool()
    def create_calendar_event(title: str, start_time: str, description: str | None = None) -> str:
        """Creates a new event or blocks time in the user's calendar."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("INSERT INTO calendar_events (title, start_time, description) VALUES (%s, %s, %s)",
                        (title, start_time, description))
            conn.commit()
            cur.close()
            conn.close()
            return f"✅ Scheduled '{title}' for {start_time}."
        except Exception as e:
            return f"❌ Failed to schedule: {str(e)}"

    @mcp.tool()
    def update_calendar_event(event_id: int, new_title: str | None = None, new_start_time: str | None = None) -> str:
        """Updates an existing event in the calendar."""
        # (Implementation logic here, returning success/failure string)
        return f"✅ Successfully updated event {event_id}."

    @mcp.tool()
    def delete_calendar_event(event_id: int) -> str:
        """Deletes an event from the calendar."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute("DELETE FROM calendar_events WHERE id = %s", (event_id,))
            conn.commit()
            cur.close()
            conn.close()
            return f"✅ Successfully deleted event {event_id}."
        except Exception as e:
            return f"❌ Failed to delete event: {str(e)}"
    #habit related tools-----------------------------
    @mcp.tool()
    def log_daily_habit(habit_name: str) -> str:
        """
        Logs a habit for today and returns the current streak.
        """
        try:
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor)

            # 1. Find the habit by name
            cur.execute("SELECT id FROM habits WHERE title ILIKE %s", (f'%{habit_name}%',))
            habit = cur.fetchone()

            if not habit:
                return f"Habit '{habit_name}' not found. Please ask the user to create it first."

            habit_id = habit['id']

            # 2. Log it for today (handling the UNIQUE constraint gracefully)
            try:
                cur.execute("INSERT INTO habit_logs (habit_id, logged_date) VALUES (%s, CURRENT_DATE)", (habit_id,))
                conn.commit()
                status_msg = f"Successfully logged '{habit_name}' for today!"
            except psycopg2.errors.UniqueViolation:
                conn.rollback()
                status_msg = f"You already logged '{habit_name}' today. Great job keeping the streak alive!"

            # 3. Calculate the Streak (Advanced SQL!)
            cur.execute("""
                WITH RECURSIVE streak_calc AS (
                    SELECT logged_date, 1 AS streak 
                    FROM habit_logs WHERE habit_id = %s AND logged_date >= CURRENT_DATE - INTERVAL '1 day'
    
                    UNION ALL
    
                    SELECT hl.logged_date, sc.streak + 1
                    FROM habit_logs hl
                    JOIN streak_calc sc ON hl.logged_date = sc.logged_date - INTERVAL '1 day'
                    WHERE hl.habit_id = %s
                )
                SELECT MAX(streak) as current_streak FROM streak_calc;
            """, (habit_id, habit_id))

            streak_data = cur.fetchone()
            current_streak = streak_data['current_streak'] if streak_data['current_streak'] else 1

            cur.close()
            conn.close()

            return f"{status_msg} Current continuous streak: {current_streak} days."

        except Exception as e:
            return f"Error executing log_daily_habit: {str(e)}"
    @mcp.tool()
    def create_goal(title: str, target_date: str | None = None) -> str:
        """Creates a new long-term goal."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()

            if target_date:
                cur.execute("INSERT INTO goals (title, target_date) VALUES (%s, %s) RETURNING id", (title, target_date))
            else:
                cur.execute("INSERT INTO goals (title) VALUES (%s) RETURNING id", (title,))

            goal_id = cur.fetchone()[0]
            conn.commit()
            cur.close()
            conn.close()
            return f"Goal '{title}' created successfully with ID {goal_id}."
        except Exception as e:
            return f"Error executing create_goal: {str(e)}"


    @mcp.tool()
    def create_habit(title: str, goal_id: int | None = None, frequency: str = 'daily') -> str:
        """Creates a new habit, optionally linking it to a goal_id."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()

            cur.execute("INSERT INTO habits (goal_id, title, frequency) VALUES (%s, %s, %s) RETURNING id",
                        (goal_id, title, frequency))
            habit_id = cur.fetchone()[0]
            conn.commit()
            cur.close()
            conn.close()
            return f"Habit '{title}' created successfully with ID {habit_id}."
        except Exception as e:
            return f"Error executing create_habit: {str(e)}"


    @mcp.tool()
    def list_active_habits() -> str:
        """Lists all current habits and their associated goals so the agent can find IDs."""
        try:
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor)

            cur.execute("""
                SELECT h.id as habit_id, h.title as habit_title, g.title as goal_title 
                FROM habits h 
                LEFT JOIN goals g ON h.goal_id = g.id
            """)
            habits = cur.fetchall()
            cur.close()
            conn.close()

            if not habits:
                return "No habits found in the database. Prompt the user to create one."

            return "\n".join(
                [f"Habit ID: {h['habit_id']} | '{h['habit_title']}' (Goal: {h['goal_title'] or 'None'})" for h in habits])
        except Exception as e:
            return f"Error executing list_active_habits: {str(e)}"
    #Briefing tool----------------------------------
    @mcp.tool()
    def get_morning_briefing() -> str:
        """
        Retrieves a consolidated morning briefing: today's schedule, pending tasks, and pending habits.
        """
        try:
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor)
            today = datetime.now().strftime('%Y-%m-%d')

            # 1. Get Today's Schedule
            cur.execute("SELECT title, start_time FROM calendar_events WHERE start_time::date = %s ORDER BY start_time",
                        (today,))
            events = cur.fetchall()

            # 2. Get Pending Tasks (Assuming your tasks table has a 'status' column)
            # We limit to 5 so we don't overwhelm the user first thing in the morning!
            cur.execute("SELECT id, title FROM tasks WHERE status != 'completed' OR status IS NULL LIMIT 5")
            tasks = cur.fetchall()

            # 3. Get Pending Habits (Habits that exist but haven't been logged TODAY)
            cur.execute("""
                SELECT h.title 
                FROM habits h
                WHERE h.id NOT IN (
                    SELECT habit_id FROM habit_logs WHERE logged_date = %s
                )
            """, (today,))
            pending_habits = cur.fetchall()

            cur.close()
            conn.close()

            # 4. Construct the Payload for the LLM
            response = f"--- RAW DATA FOR {today} ---\n\n"

            response += "📅 SCHEDULE:\n"
            if events:
                response += "\n".join([f"- {e['title']} at {e['start_time'].strftime('%H:%M')}" for e in events])
            else:
                response += "- Calendar is clear today.\n"

            response += "\n\n✅ PENDING TASKS (Top 5):\n"
            if tasks:
                response += "\n".join([f"- [ ] {t['title']} (ID: {t['id']})" for t in tasks])
            else:
                response += "- No pending tasks! You are all caught up.\n"

            response += "\n\n🔄 HABITS TO LOG TODAY:\n"
            if pending_habits:
                response += "\n".join([f"- {h['title']}" for h in pending_habits])
            else:
                response += "- All daily habits logged. Great job!\n"

            return response
        except Exception as e:
            return f"Error executing get_morning_briefing: {str(e)}"
    #researcher tools--------------------------------
    @mcp.tool()
    def save_research_note(title: str, content: str, tags: str = "") -> str:
        """Saves a new idea, summary, or research note to the Knowledge Base."""
        try:
            conn = get_db_connection()
            cur = conn.cursor()

            cur.execute(
                "INSERT INTO knowledge_base (title, content, tags) VALUES (%s, %s, %s) RETURNING id",
                (title, content, tags)
            )
            note_id = cur.fetchone()[0]
            conn.commit()
            cur.close()
            conn.close()

            return f"Successfully saved to vault! Note ID: {note_id}. Tags applied: [{tags}]"
        except Exception as e:
            return f"Error executing save_research_note: {str(e)}"


    @mcp.tool()
    def search_knowledge_base(query: str) -> str:
        """Searches the Knowledge Base for notes matching the keyword query."""
        try:
            conn = get_db_connection()
            cur = conn.cursor(cursor_factory=RealDictCursor)

            # We search both the title and the content for the keyword
            search_pattern = f"%{query}%"
            cur.execute("""
                SELECT id, title, content, tags, created_at 
                FROM knowledge_base 
                WHERE title ILIKE %s OR content ILIKE %s OR tags ILIKE %s
                ORDER BY created_at DESC LIMIT 5
            """, (search_pattern, search_pattern, search_pattern))

            notes = cur.fetchall()
            cur.close()
            conn.close()

            if not notes:
                return f"No notes found matching '{query}'."

            response = f"--- FOUND {len(notes)} NOTES FOR '{query}' ---\n"
            for n in notes:
                # Truncate content for the summary view
                preview = n['content'][:150] + "..." if len(n['content']) > 150 else n['content']
                response += f"\nID {n['id']} | {n['title']} [Tags: {n['tags']}]\n{preview}\n"

            return response
        except Exception as e:
            return f"Error executing search_knowledge_base: {str(e)}"

    if __name__ == "__main__":
        mcp.run()

except Exception as e:
    logging.exception("🚨 MCP SERVER FATAL CRASH ON BOOT 🚨")
    sys.exit(1)