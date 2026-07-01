# ============================================
# MOCK SAP AGENT — Pretends to be SAP S/4HANA
# ============================================
# This agent:
# 1. Publishes an Agent Card (SAP's business card)
# 2. Receives order creation tasks from Salesforce
# 3. Pretends to create an SAP Sales Order
# 4. Returns a fake SAP Order Number back

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
import uvicorn
import uuid
import random
from datetime import datetime, timedelta

app = FastAPI(title="Mock SAP S/4HANA Agent")

# ─────────────────────────────────────────
# STEP A: The Agent Card — SAP's Business Card
# Salesforce reads this first to know:
# - What can SAP do?
# - Where is SAP?
# - How to authenticate?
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
                    "Create a sales order for Acme Corp for 10 units of Product X"
                ]
            }
        ],
        "capabilities": {
            "streaming": False,
            "pushNotifications": False
        },
        "authentication": {
            "type": "none"
            # In real SAP: this would be oauth2
            # We skip auth for local testing
        },
        "provider": {
            "name": "Your Company SAP Team",
            "url": "https://yourcompany.com"
        }
    }


# ─────────────────────────────────────────
# STEP B: Task Receiver — The Work Order Inbox
# Salesforce sends order details here
# ─────────────────────────────────────────
@app.post("/a2a/tasks")
async def receive_task(request: Request):
    # Read what Salesforce sent
    body = await request.json()

    task_id = body.get("task_id", str(uuid.uuid4()))
    order_data = body.get("data", {})

    print("\n" + "="*50)
    print("📦 NEW TASK RECEIVED FROM SALESFORCE")
    print("="*50)
    print(f"Task ID     : {task_id}")
    print(f"Customer    : {order_data.get('customer_name', 'Unknown')}")
    print(f"Order Value : ${order_data.get('total_order_value', 0):,}")
    print(f"Products    : {len(order_data.get('line_items', []))} items")
    print("="*50)

    # Simulate SAP processing time (in real SAP this hits the API)
    # For mock: we just generate a fake SAP order number
    sap_order_number = f"SAP-SO-2026-{random.randint(10000, 99999)}"
    delivery_date = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")

    print(f"✅ SAP Order Created: {sap_order_number}")
    print(f"📅 Delivery Date   : {delivery_date}")

    # Send back the result to Salesforce
    return JSONResponse({
        "task_id": task_id,
        "status": "completed",
        "artifact": {
            "sap_order_number": sap_order_number,
            "sap_order_status": "Confirmed",
            "estimated_delivery_date": delivery_date,
            "warehouse": "Houston Warehouse - Bay 3",
            "message": f"Sales Order {sap_order_number} created successfully in SAP S/4HANA"
        }
    })


# ─────────────────────────────────────────
# STEP C: Task Status Checker
# Salesforce can check: "Hey is my task done?"
# ─────────────────────────────────────────
@app.get("/a2a/tasks/{task_id}")
async def get_task_status(task_id: str):
    # In real SAP: look up actual task status
    # For mock: always return completed
    return JSONResponse({
        "task_id": task_id,
        "status": "completed",
        "message": "Task completed successfully"
    })


# ─────────────────────────────────────────
# START THE SERVER
# ─────────────────────────────────────────
if __name__ == "__main__":
    print("\n🚀 Mock SAP Agent is starting...")
    print("📇 Agent Card  : http://localhost:8000/.well-known/agent.json")
    print("📬 Task Inbox  : http://localhost:8000/a2a/tasks")
    print("🔍 Status Check: http://localhost:8000/a2a/tasks/{task_id}")
    print("\nWaiting for Salesforce to call...\n")
    uvicorn.run(app, host="0.0.0.0", port=8001)
