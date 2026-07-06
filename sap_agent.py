from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
import uvicorn
import uuid
import random
from datetime import datetime, timedelta
import secrets

app = FastAPI(title="Mock SAP S/4HANA Agent")

# ─────────────────────────────────────────
# MOCK TOKEN STORE
# In real SAP this would be a proper OAuth server
# ─────────────────────────────────────────
VALID_TOKENS = {}
CLIENT_ID = "salesforce-agent-client"
CLIENT_SECRET = "salesforce-agent-secret-2026"

# ─────────────────────────────────────────
# STEP 1: AGENT CARD
# SAP publishes its capabilities and auth info
# Salesforce reads this FIRST before doing anything
# ─────────────────────────────────────────
@app.get("/.well-known/agent.json")
async def agent_card():
    return {
        "name": "SAP S/4HANA Sales Order Agent",
        "description": "Creates and manages Sales Orders in SAP S/4HANA",
        "version": "1.0.0",
        "url": "https://sap-mock-agent.onrender.com/a2a",
        "skills": [
            {
                "id": "create_sales_order",
                "name": "Create Sales Order",
                "description": "Creates a new Sales Order in SAP S/4HANA",
                "examples": [
                    "Create a sales order for Acme Corp"
                ]
            }
        ],
        "capabilities": {
            "streaming": False,
            "pushNotifications": False
        },
        # This tells Salesforce HOW to authenticate
        # Salesforce reads this from Agent Card
        "authentication": {
            "type": "oauth2",
            "tokenUrl": "https://sap-mock-agent.onrender.com/oauth/token",
            "grantType": "client_credentials",
            "clientId": CLIENT_ID
        },
        "provider": {
            "name": "Apex Manufacturing Co. SAP Team",
            "url": "https://apexmanufacturing.com"
        }
    }

# ─────────────────────────────────────────
# STEP 2: AUTHENTICATION ENDPOINT
# Salesforce calls this to get an access token
# after reading the Agent Card
# ─────────────────────────────────────────
@app.post("/oauth/token")
async def get_token(request: Request):
    body = await request.form()
    
    client_id     = body.get("client_id")
    client_secret = body.get("client_secret")
    grant_type    = body.get("grant_type")
    
    print("\n========================================")
    print("🔐 AUTHENTICATION REQUEST")
    print(f"Client ID  : {client_id}")
    print(f"Grant Type : {grant_type}")
    print("========================================")
    
    # Validate credentials
    if client_id != CLIENT_ID or client_secret != CLIENT_SECRET:
        print("❌ Authentication FAILED — Invalid credentials")
        raise HTTPException(
            status_code=401,
            detail="Invalid client credentials"
        )
    
    # Generate access token
    token = secrets.token_hex(32)
    VALID_TOKENS[token] = {
        "client_id": client_id,
        "expires_at": datetime.now() + timedelta(hours=1)
    }
    
    print(f"✅ Token issued: {token[:10]}...")
    
    return JSONResponse({
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": 3600
    })

# ─────────────────────────────────────────
# HELPER: Validate Token on every request
# ─────────────────────────────────────────
def validate_token(request: Request):
    auth_header = request.headers.get("Authorization", "")
    
    if not auth_header.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Missing or invalid Authorization header"
        )
    
    token = auth_header.replace("Bearer ", "")
    
    if token not in VALID_TOKENS:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )
    
    token_data = VALID_TOKENS[token]
    if datetime.now() > token_data["expires_at"]:
        del VALID_TOKENS[token]
        raise HTTPException(
            status_code=401,
            detail="Token expired"
        )
    
    print(f"✅ Token validated for: {token_data['client_id']}")
    return token

# ─────────────────────────────────────────
# TASK STORE
# Stores tasks so Salesforce can poll status
# ─────────────────────────────────────────
TASKS = {}

# ─────────────────────────────────────────
# STEP 3: TASK CREATION
# Salesforce sends order details here
# SAP creates the order and stores task
# ─────────────────────────────────────────
@app.post("/a2a/tasks")
async def receive_task(request: Request):
    # Validate token first
    validate_token(request)
    
    body = await request.json()
    task_id    = body.get("task_id", str(uuid.uuid4()))
    order_data = body.get("data", {})
    
    print("\n========================================")
    print("📦 NEW TASK RECEIVED FROM SALESFORCE")
    print("========================================")
    print(f"Task ID     : {task_id}")
    print(f"Customer    : {order_data.get('customer_name', 'Unknown')}")
    print(f"Order Value : ${order_data.get('total_order_value', 0):,}")
    print("========================================")
    
    # Store task as "working" first
    TASKS[task_id] = {
        "task_id"   : task_id,
        "status"    : "working",
        "order_data": order_data,
        "artifact"  : None
    }
    
    # Simulate SAP processing
    # sap_order_number = f"SAP-SO-2026-{random.randint(10000, 99999)}"
    sap_order_number = f"SAPORDER-{random.randint(1000, 9999)}-CONFIRMED"
    delivery_date    = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
    
    print(f"✅ SAP Order Created : {sap_order_number}")
    print(f"📅 Delivery Date    : {delivery_date}")
    
    # Update task to completed
    artifact = {
        "sap_order_number"       : sap_order_number,
        "sap_order_status"       : "Confirmed",
        "estimated_delivery_date": delivery_date,
        "warehouse"              : "Houston Warehouse - Bay 3",
        "message"                : f"Order {sap_order_number} created successfully in SAP S/4HANA"
    }
    
    TASKS[task_id]["status"]   = "completed"
    TASKS[task_id]["artifact"] = artifact
    
    # Return task ID immediately
    # Salesforce will poll for status
    return JSONResponse({
        "task_id" : task_id,
        "status"  : "completed",
        "artifact": artifact
    })

# ─────────────────────────────────────────
# STEP 4: TASK STATUS POLLING
# Salesforce calls this to check:
# "Is my order done yet?"
# ─────────────────────────────────────────
@app.get("/a2a/tasks/{task_id}")
async def get_task_status(task_id: str, request: Request):
    # Validate token
    validate_token(request)
    
    print(f"\n🔍 STATUS CHECK for Task: {task_id}")
    
    if task_id not in TASKS:
        raise HTTPException(
            status_code=404,
            detail=f"Task {task_id} not found"
        )
    
    task = TASKS[task_id]
    
    print(f"Status: {task['status']}")
    
    return JSONResponse({
        "task_id" : task_id,
        "status"  : task["status"],
        "artifact": task.get("artifact")
    })

# ─────────────────────────────────────────
# HEALTH CHECK
# Keeps Render.com awake
# ─────────────────────────────────────────
@app.get("/health")
async def health_check():
    return {
        "status": "alive",
        "agent" : "SAP Mock Agent",
        "time"  : str(datetime.now())
    }

if __name__ == "__main__":
    print("🚀 Mock SAP Agent starting...")
    print("📇 Agent Card  : /.well-known/agent.json")
    print("🔐 OAuth Token : /oauth/token")
    print("📬 Task Inbox  : /a2a/tasks")
    print("🔍 Task Status : /a2a/tasks/{task_id}")
    uvicorn.run(app, host="0.0.0.0", port=10000)
