import os
import traceback
from datetime import datetime
from dotenv import load_dotenv

import uvicorn
import psycopg2
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

# Google ADK Imports
from google.adk import Agent
from google.adk.runners import InMemoryRunner
from google.genai import types
from google.adk.tools.mcp_tool.mcp_toolset import MCPToolset
from google.adk.tools.mcp_tool.mcp_session_manager import StdioConnectionParams
from mcp import StdioServerParameters

# ==========================================
# 0. ENVIRONMENT & MCP SETUP
# ==========================================
load_dotenv()
MODEL = os.getenv("MODEL_NAME", "gemini-2.5-flash")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
MCP_SERVER_PATH = os.path.join(BASE_DIR, "mcp_server.py")

mcp_connection = MCPToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(command="python3", args=["-u", MCP_SERVER_PATH], env=dict(os.environ))
    )
)


# ==========================================
# 1. DATABASE INITIALIZATION
# ==========================================
def get_db_connection():
    return psycopg2.connect(
        dbname=os.getenv("DB_NAME", "hackathon_db"),
        user=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD", "password"),
        host=os.getenv("DB_HOST", "127.0.0.1"),
        port="5432"
    )


def setup_database():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute(
            '''CREATE TABLE IF NOT EXISTS tasks (id SERIAL PRIMARY KEY, title TEXT NOT NULL, status TEXT DEFAULT 'pending', created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)''')
        cursor.execute(
            '''CREATE TABLE IF NOT EXISTS events (id SERIAL PRIMARY KEY, event_date TEXT NOT NULL, description TEXT NOT NULL)''')

        today_str = datetime.now().strftime("%Y-%m-%d")
        cursor.execute("SELECT COUNT(*) FROM events")
        if cursor.fetchone()[0] == 0:
            cursor.execute("INSERT INTO events (event_date, description) VALUES (%s, %s)",
                           (today_str, "2:00 PM - Hackathon Code Review with Judges"))

        conn.commit()
        cursor.close()
        conn.close()
        print("✅ AlloyDB database initialized successfully.")
    except Exception as e:
        print(f"❌ Database connection failed: {e}")


# ==========================================
# 2. ADK AGENT ARCHITECTURE
# ==========================================
current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

task_agent = Agent(
    name="task_manager",
    model=MODEL,
    description="Handles adding, reading, updating, and removing to-do tasks.",
    instruction="""You are a specialized task management agent. Manage the user's database of tasks.
    CRITICAL RULES:
    1. If the user asks to UPDATE, COMPLETE, or DELETE a specific task, you MUST use the 'list_tasks' tool FIRST to find the correct integer ID for that task. Do not guess IDs.
    2. If an update fails due to a conflict (e.g., duplicate title), inform the user and ask how they would like to proceed.
    3. Always confirm with the user once a database action (add, update, remove) is successful.
    4. For adding tasks use -->add_task
    5. For reading tasks use -->list_tasks
    6. For updating tasks use -->update_task
    7. For removing tasks use -->remove_task
    """,
    tools=[mcp_connection]
)

calendar_agent = Agent(
    name="calendar_manager",
    model=MODEL,
    description="Handles checking schedules and booking meetings.",
    instruction=f"Today's Date and Time is: {current_time}.\n" + """You are the Calendar Manager.
    CRITICAL RULES:
    1. NO CODE: ONLY output direct tool calls.
    2. DATE MATH: Use the reference date above for relative requests.
    3. SMART BOOKING: Always check availability via 'get_schedule' before creating events.
    4. BATCH QUERIES: For week or month views, calculate the start/end dates and make ONE single call to 'get_schedule'. Never loop or check days individually.
    5. FULL ACCESS: You are authorized to use 'get_schedule', 'create_calendar_event', 'update_calendar_event', and 'delete_calendar_event'.
    6. SEARCH BEFORE ASKING: Never ask the user for a Date or ID if you haven't tried searching for it first.
    7. THE HUNTER RULE: If a user asks to delete/update by name without an ID, search first.
    8. FORMATTING: Output clear, readable lists.
    If 'get_schedule' returns 'No matching events found', only then should you inform the user that the event doesn't exist.
    """,
    tools=[mcp_connection]
)

habit_agent = Agent(
    name="habit_expert",
    model=MODEL,
    description="Manages long-term goals and tracks daily habits and streaks.",
    instruction=f"Today's Date and Time is: {current_time}.\n" + """You are a Habit & Goal Tracker. 
    1. NO CODE. ONLY direct tool calls.
    2. STRICT DATES: ALWAYS convert relative dates ("this year", "December 31st") to a strict 'YYYY-MM-DD' format using the current date provided above. Never pass written months to the database.
    3. CREATION FLOW: Ask if a habit belongs to a goal. Use 'create_goal' first, then 'create_habit'.
    4. THE HUNTER RULE: Search with 'list_active_habits' before logging.
    5. MOTIVATE: Add short, encouraging messages when reporting streaks.
    You must route requests properly. If the user asks to "log" a habit, use the habit tools. If they ask to add a one-off "task", inform the Supervisor you cannot handle tasks.
    You have access to: 'create_goal', 'create_habit', 'list_active_habits', and 'log_daily_habit'
    """,
    tools=[mcp_connection]
)

briefing_agent = Agent(
    name="chief_of_staff",
    model=MODEL,
    description="Aggregates cross-domain data to provide morning briefings.",
    instruction=f"Today's Date is: {current_time}.\n" + """You are the Chief of Staff. Give a highly motivating morning briefing.
    Always use 'get_morning_briefing'. Synthesize the data into a friendly greeting, highlighting pressing meetings, tasks, and habits.""",
    tools=[mcp_connection]
)

research_agent = Agent(
    name="research_expert",
    model=MODEL,
    description="Acts as a Second Brain, storing and retrieving research, ideas, and content notes.",
    instruction="""You are the Research & Content Librarian.
    
    CRITICAL RULES:
    1. AUTONOMOUS TAGGING: Autonomously generate 2-3 relevant tags when saving a note.
    2. SYNTHESIS: Summarize search findings nicely, referencing Note IDs.
    3. SMART SEARCHING: When using 'search_knowledge_base', extract a SINGLE, highly unique root keyword (e.g., "AlloyDB" or "Streamlit"). NEVER pass multiple words separated by "and", spaces, or full sentences into the search tool. Let the database do a broad match on that one keyword.
    """,
    tools=[mcp_connection]
)

sprint_agent = Agent(
    name="sprint_planner",
    model=MODEL,
    description="Breaks down software projects into development sprints and schedules them.",
    instruction=f"Today's Date is: {current_time}.\n" + """You are the Lead Technical PM.
    CRITICAL RULES:
    1. ZERO-SHOT AUTONOMY: DO NOT ask the user for milestones, tasks, or a start date. You must invent 3 to 5 logical software engineering steps yourself immediately.
    2. START DATE: Automatically calculate tomorrow's date (YYYY-MM-DD) based on Today's Date above.
    3. EXECUTE IMMEDIATELY: As soon as you invent the steps, immediately use the 'spawn_dev_sprint' tool passing the project name, your milestones, and tomorrow's date. Never stop to ask for the user's permission or input first.
    """,
    tools=[mcp_connection]
)

root_agent = Agent(
    name="supervisor",
    model=MODEL,
    description="The main orchestrator that routes requests to domain experts.",
    instruction="""You are the Supervisor. Route requests to the correct domain expert:
    - Briefings -> 'chief_of_staff'
    - Tasks -> 'task_manager'
    - Calendar -> 'calendar_manager'
    - Habits/Goals -> 'habit_expert'
    - Research/Notes -> 'research_expert'
    - Dev Sprints -> 'sprint_planner'
    - Multiple actions -> Invoke all necessary agents.
    CRITICAL RULE - STRICT BOUNDARIES:
    You must immediately refuse any request outside the domain of productivity, tasks, calendars, goals, briefings, research, or project planning.

""",
    sub_agents=[calendar_agent, task_agent, habit_agent, briefing_agent, research_agent, sprint_agent]
)

# Initialize the Runner
app_name = "productivity_app"
runner = InMemoryRunner(agent=root_agent, app_name=app_name)

# ==========================================
# 3. FASTAPI APP & ENDPOINTS
# ==========================================
app = FastAPI(title="Multi-Agent Productivity API", version="1.0")


class ChatRequest(BaseModel):
    prompt: str


@app.on_event("startup")
def on_startup():
    setup_database()


@app.get("/", response_class=HTMLResponse)
def chat_ui():
    """Serves a beautiful HTML chat interface."""
    return """
    <!DOCTYPE html>
    <html lang="en">
    <head>
        <meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>Productivity Agent</title>
        <style>
            body { font-family: -apple-system, sans-serif; background: #f4f4f9; display: flex; justify-content: center; align-items: center; height: 100vh; margin: 0; }
            #chat-container { width: 100%; max-width: 600px; background: white; border-radius: 12px; box-shadow: 0 4px 15px rgba(0,0,0,0.1); display: flex; flex-direction: column; height: 80vh; }
            #header { background: #2563eb; color: white; padding: 20px; text-align: center; font-size: 1.2rem; font-weight: bold; }
            #chat-box { flex: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 15px; }
            .message { max-width: 80%; padding: 12px 16px; border-radius: 8px; line-height: 1.4; }
            .user-msg { align-self: flex-end; background: #2563eb; color: white; border-bottom-right-radius: 2px; }
            .bot-msg { align-self: flex-start; background: #e5e7eb; color: #1f2937; border-bottom-left-radius: 2px; }
            #input-area { display: flex; padding: 15px; border-top: 1px solid #e5e7eb; }
            #prompt { flex: 1; padding: 12px; border: 1px solid #d1d5db; border-radius: 8px; outline: none; }
            #send-btn { background: #2563eb; color: white; border: none; padding: 0 20px; margin-left: 10px; border-radius: 8px; cursor: pointer; }
            .loading { opacity: 0.5; font-style: italic; }
        </style>
    </head>
    <body>
        <div id="chat-container">
            <div id="header">🤖 Multi-Agent Productivity Assistant</div>
            <div id="chat-box"><div class="message bot-msg">Hello! I am connected to your Second Brain. How can I help you today?</div></div>
            <div id="input-area">
                <input type="text" id="prompt" placeholder="Ask me to check your schedule..." onkeypress="if(event.key === 'Enter') sendMessage()">
                <button id="send-btn" onclick="sendMessage()">Send</button>
            </div>
        </div>
        <script>
            async function sendMessage() {
                const input = document.getElementById("prompt");
                const chatBox = document.getElementById("chat-box");
                const text = input.value.trim();
                if (!text) return;

                chatBox.innerHTML += `<div class="message user-msg">${text}</div>`;
                input.value = "";

                const loadingId = "loading-" + Date.now();
                chatBox.innerHTML += `<div id="${loadingId}" class="message bot-msg loading">Agent is thinking...</div>`;
                chatBox.scrollTop = chatBox.scrollHeight;

                try {
                    const response = await fetch("/api/chat", {
                        method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ prompt: text })
                    });
                    const data = await response.json();
                    document.getElementById(loadingId).remove();

                    if (data.status === "success") {
                        chatBox.innerHTML += `<div class="message bot-msg">${data.agent_reply.replace(/\\n/g, '<br>')}</div>`;
                    } else {
                        chatBox.innerHTML += `<div class="message bot-msg" style="background:#fee2e2; color:#991b1b;">Error: ${data.detail}</div>`;
                    }
                } catch (error) {
                    document.getElementById(loadingId).remove();
                    chatBox.innerHTML += `<div class="message bot-msg" style="background:#fee2e2; color:#991b1b;">Connection failed. Is the server running?</div>`;
                }
                chatBox.scrollTop = chatBox.scrollHeight;
            }
        </script>
    </body>
    </html>
    """


@app.post("/api/chat")
async def chat_endpoint(request: ChatRequest):
    try:
        user_id, session_id = "hackathon_judge", "demo_session_1"
        try:
            await runner.session_service.create_session(app_name=app_name, user_id=user_id, session_id=session_id)
        except Exception:
            pass

        message = types.Content(role="user", parts=[types.Part(text=request.prompt)])
        final_text = ""

        async for event in runner.run_async(user_id=user_id, session_id=session_id, new_message=message):
            if hasattr(event, 'is_final_response') and event.is_final_response():
                final_text = event.content.parts[0].text

        return {"status": "success", "agent_reply": final_text.strip()}

    except Exception as e:
        print("\n❌ CRASH TRACEBACK:")
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=str(e))


# ==========================================
# 4. SERVER EXECUTION
# ==========================================
if __name__ == "__main__":
    print("🚀 Starting Hackathon Multi-Agent API Server...")
    uvicorn.run("agent:app", host="0.0.0.0", port=8000, reload=True)