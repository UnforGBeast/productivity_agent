# 🧠 Autonomous Second Brain (Multi-Agent Productivity OS)

> **Eliminating the "Fragmentation Tax" through Autonomous Orchestration.**

An AI-driven microservices architecture that bridges the gap between natural language intent and complex database execution. It doesn't just manage your tasks—it actively builds multi-day development sprints, tracks habits, and organizes unstructured research using the Model Context Protocol (MCP) and Google Cloud AlloyDB.

## 🚀 The Architecture

This system moves beyond isolated chatbots by utilizing a **Hierarchical Multi-Agent System**:
* **The Supervisor (Router):** Evaluates user intent and strictly routes prompts to the correct domain expert, refusing out-of-scope requests.
* **Sprint Planner:** Zero-shot scaffolding. Takes a project idea, invents 3-5 engineering milestones, and schedules them across your calendar and task board.
* **Chief of Staff:** Aggregates structured data (tasks, meetings, habits) into a unified executive morning briefing.
* **Knowledge Vault:** Ingests unstructured research, autonomously generates metadata tags, and retrieves them via smart keywords.
* **Calendar & Task Managers:** Handles specific CRUD operations with smart constraints (e.g., preventing double-booking).

### 🛠️ Tech Stack
* **AI/Orchestration:** Google Gemini 2.5 Flash + Google ADK (Agent Development Kit)
* **Execution Bridge:** Model Context Protocol (MCP) via Stdio
* **Database:** Google Cloud AlloyDB (PostgreSQL)
* **Backend:** FastAPI
* **Frontend UI:** Streamlit (Real-time reactive dashboard) + HTML/JS (Chat UI)

---

## ⚡ Features

* **Zero-Shot Macro Generation:** Type "Plan a dev sprint for an AI content detector" and watch the system populate your database and calendar simultaneously.
* **Autonomous Tagging:** Save raw notes and let the system categorize and tag them for future retrieval.
* **Cross-Domain Routing:** Issue multi-part commands (e.g., "Schedule a meeting and save a note") and the Supervisor will split the tasks.
* **Real-Time Dual Sync:** Watch the lightweight Streamlit dashboard instantly update as the AI executes backend SQL transactions.

---

## 📦 Installation & Setup

### 1. Prerequisites
* Python 3.10+ (Using `uv` package manager recommended)
* Google Cloud SDK (for AlloyDB Auth Proxy)
* PostgreSQL local client (for testing)

### 2. Clone the Repository
```bash
git clone [https://github.com/yourusername/autonomous-second-brain.git](https://github.com/yourusername/autonomous-second-brain.git)
cd autonomous-second-brain
```
### 3. Environment Variables
``` Setting up .env file
MODEL_NAME="gemini-2.5-flash"
GEMINI_API_KEY="your_api_key_here"

# Database Credentials
DB_USER="postgres"
DB_PASSWORD="your_database_password"
DB_NAME="postgres"
DB_HOST="127.0.0.1" # Using localhost for the AlloyDB proxy tunnel
```
### 4. Install Dependencies
```bash
uv pip install -r requirements.txt
```
---
## Running the Ecosystem
You will need three separate terminal windows to run the full architecture locally or in Google Cloud Shell.

### Terminal 1: The Secure Database Tunnel
Start the Google Cloud AlloyDB Auth Proxy to allow secure local connections.
```bash
./alloydb-auth-proxy "projects/YOUR_PROJECT/locations/YOUR_REGION/clusters/YOUR_CLUSTER/instances/YOUR_INSTANCE"
```

### Terminal 2: The Multi-Agent API & Chat Interface
Start the FastAPI server. This initializes the database, the Google ADK runner, and serves the Chat UI on port 8000.
```bash
python3 agent.py
```
Access the Chat UI at: http://localhost:8000

### Terminal 3: The Reactive Streamlit Dashboard

Launch the real-time visual dashboard.
(Note: If running in Google Cloud Shell, use the flags below to bypass WebSocket CORS blocking).

```Bash
streamlit run dashboard.py \
  --server.enableCORS=false \
  --server.enableXsrfProtection=false \
  --server.address=0.0.0.0 \
  --server.port=8080
```
Access the Dashboard at: http://localhost:8080 (or via Cloud Shell Web Preview on port 8080).

## 🧪 Quickstart Prompts (Testing the System) 
Once both UIs are running, test the AI's capabilities by pasting these into the Chat UI:

Test the Sprint Planner (Batch Execution):

* "Spin up a dev sprint for a Simple Weather App."

Test the Knowledge Vault (Unstructured Data):

* "Save a note: AlloyDB proxy is required for local Streamlit connections to Google Cloud."

Test the Executive Briefing (Cross-Domain Retrieval):

* "Give me my morning briefing."

Test the Smart Constraints:

* "Book a strategy call tomorrow at 2 PM." (Then try to book another call at the exact same time).

#### Note: Make  sure below apis are enabled on your cloud console
  run.googleapis.com \
  artifactregistry.googleapis.com \
  cloudbuild.googleapis.com \
  aiplatform.googleapis.com \
  compute.googleapis.com
``` Project environment setup
PROJECT_ID=$(gcloud config get-value project)
PROJECT_NUMBER=$(gcloud projects describe $PROJECT_ID --format="value(projectNumber)")
SA_NAME=lab2-cr-service
```
```bash
cat <<EOF > .env
PROJECT_ID=$PROJECT_ID
PROJECT_NUMBER=$PROJECT_NUMBER
SA_NAME=$SA_NAME
SERVICE_ACCOUNT=${SA_NAME}@${PROJECT_ID}.iam.gserviceaccount.com
MODEL="gemini-2.5-flash"
EOF
```
### Setup IAM permissions
```bash
source .env
```
Create a dedicated service account
```bash
gcloud iam service-accounts create ${SA_NAME} \
    --display-name="Service Account for productivity  agent "
```
Give the user Vertex AI permissions
```bash

gcloud projects add-iam-policy-binding $PROJECT_ID \
  --member="serviceAccount:$SERVICE_ACCOUNT" \
  --role="roles/aiplatform.user"
```
#### This project does not requires Gemini API key as its  using the service account to  directly  connect to Vertex AI and using the gemini model from there. If you want to  use Gemini API key then you'd have to paas it exclusive in environment variables and agent model definition.
