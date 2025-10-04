from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any
import uuid, json, os, time, math

APP_DIR = os.path.dirname(__file__)
DATA_DIR = os.path.join(APP_DIR, "data")
OUTBOX_DIR = os.path.join(APP_DIR, "outbox")
VENDOR_FILE = os.path.join(APP_DIR, "vendor_directory.json")

os.makedirs(DATA_DIR, exist_ok=True)
os.makedirs(OUTBOX_DIR, exist_ok=True)

app = FastAPI(title="Funeral Planner MVP", version="0.2.1")

# --- CORS for local dev ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --------- Models ---------
class Location(BaseModel):
    city: Optional[str] = None
    country: Optional[str] = "Ireland"
    lat: Optional[float] = None
    lon: Optional[float] = None

class PlanCreate(BaseModel):
    client_name: str
    contact_email: Optional[str] = None
    location: Location = Field(default_factory=Location)
    religion: Optional[str] = None
    style: Optional[str] = None
    disposition: str
    budget_eur: Optional[float] = None
    wants_flowers: bool = True
    wants_music: bool = True
    wants_printed_booklets: bool = True
    wants_transport: bool = True

class Plan(PlanCreate):
    id: str
    created_ts: float
    tasks: List[Dict[str, Any]]

class VendorSearch(BaseModel):
    type: str
    near_lat: Optional[float] = None
    near_lon: Optional[float] = None
    limit: int = 5

class VendorContact(BaseModel):
    vendor_id: str
    message: Optional[str] = None

def _save_plan(plan: Plan):
    with open(os.path.join(DATA_DIR, f"{plan.id}.json"), "w", encoding="utf-8") as f:
        json.dump(plan.model_dump(), f, indent=2)

def _load_plan(plan_id: str) -> Plan:
    path = os.path.join(DATA_DIR, f"{plan_id}.json")
    if not os.path.exists(path):
        raise HTTPException(404, "Plan not found")
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    return Plan(**data)

def _haversine(lat1, lon1, lat2, lon2):
    R = 6371.0
    from math import radians, sin, cos, atan2, sqrt
    phi1, phi2 = radians(lat1), radians(lat2)
    dphi = radians(lat2-lat1)
    dlambda = radians(lon2-lon1)
    a = sin(dphi/2)**2 + cos(phi1)*cos(phi2)*sin(dlambda/2)**2
    c = 2*atan2(sqrt(a), sqrt(1-a))
    return R*c

def _generate_tasks(plan: PlanCreate) -> List[Dict[str, Any]]:
    tasks = []
    idx = 1
    tasks.append({"id": f"t{idx}", "title": "Choose a funeral home / director", "status": "pending", "category": "funeral_home"}); idx+=1
    if plan.disposition.lower() == "burial":
        tasks.append({"id": f"t{idx}", "title": "Book church/celebrant and grave", "status": "pending", "category": "venue"}); idx+=1
    else:
        tasks.append({"id": f"t{idx}", "title": "Book ceremony location and crematorium slot", "status": "pending", "category": "venue"}); idx+=1
    if plan.wants_flowers:
        tasks.append({"id": f"t{idx}", "title": "Arrange flowers", "status": "pending", "category": "florist"}); idx+=1
    if plan.wants_music:
        tasks.append({"id": f"t{idx}", "title": "Book musicians / select music", "status": "pending", "category": "musician"}); idx+=1
    if plan.wants_printed_booklets:
        tasks.append({"id": f"t{idx}", "title": "Create & print service booklets", "status": "pending", "category": "printing"}); idx+=1
    if plan.wants_transport:
        tasks.append({"id": f"t{idx}", "title": "Arrange family & hearse transport", "status": "pending", "category": "transport"}); idx+=1
    tasks.append({"id": f"t{idx}", "title": "Draft obituary / death notice", "status": "pending", "category": "content"}); idx+=1
    tasks.append({"id": f"t{idx}", "title": "Coordinate catering / wake (optional)", "status": "pending", "category": "caterer"}); idx+=1
    tasks.append({"id": f"t{idx}", "title": "Thank-you cards / donations (optional)", "status": "pending", "category": "aftercare"}); idx+=1
    return tasks

def _vendor_directory():
    with open(VENDOR_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

@app.post("/plans", response_model=Plan)
def create_plan(input: PlanCreate):
    plan = Plan(**input.model_dump(), id=str(uuid.uuid4()), created_ts=time.time(), tasks=_generate_tasks(input))
    _save_plan(plan)
    return plan

@app.get("/plans/{plan_id}", response_model=Plan)
def get_plan(plan_id: str):
    return _load_plan(plan_id)

@app.get("/plans/{plan_id}/timeline")
def plan_timeline(plan_id: str):
    plan = _load_plan(plan_id)
    return {"plan_id": plan.id, "tasks": plan.tasks}

@app.post("/plans/{plan_id}/tasks/{task_id}/complete")
def complete_task(plan_id: str, task_id: str):
    plan = _load_plan(plan_id)
    for t in plan.tasks:
        if t["id"] == task_id:
            t["status"] = "done"
            _save_plan(plan)
            return {"ok": True}
    raise HTTPException(404, "Task not found")

@app.post("/plans/{plan_id}/vendors/search")
def vendor_search(plan_id: str, q: VendorSearch):
    _ = _load_plan(plan_id)
    vendors = _vendor_directory()
    candidates = [v.copy() for v in vendors if v["type"] == q.type]
    if q.near_lat is not None and q.near_lon is not None:
        for v in candidates:
            v["distance_km"] = _haversine(q.near_lat, q.near_lon, v["lat"], v["lon"])
        candidates.sort(key=lambda x: x.get("distance_km", 1e9))
    return {"results": candidates[: q.limit]}

@app.post("/plans/{plan_id}/vendors/contact")
def vendor_contact(plan_id: str, payload: VendorContact):
    plan = _load_plan(plan_id)
    vendors = _vendor_directory()
    vendor = next((v for v in vendors if v["id"] == payload.vendor_id), None)
    if not vendor:
        raise HTTPException(404, "Vendor not found")
    message = {
        "to_vendor": vendor,
        "plan_id": plan.id,
        "client_name": plan.client_name,
        "contact_email": plan.contact_email,
        "message": payload.message or f"Hello {vendor['name']}, we would like to enquire for a {vendor['type']} as part of a funeral arrangement."
    }
    out_path = os.path.join(OUTBOX_DIR, f"{plan.id}__{vendor['id']}.json")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(message, f, indent=2)
    return {"ok": True, "written": os.path.basename(out_path)}
