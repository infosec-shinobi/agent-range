import os, sqlite3, logging
from fastapi import FastAPI, HTTPException, Header, Request
import httpx
import jwt
from jwt import PyJWKClient
from agent_range_gateway import enforce_record

app = FastAPI(title="Agent Security Control Plane Demo")
logging.basicConfig(level=logging.INFO)
MODE = os.getenv("MODE", "registry")
DB = os.getenv("DB_PATH", "/data/registry.db")
ADMIN = os.getenv("ADMIN_KEY", "local-demo-admin-key")

def connection():
    db = sqlite3.connect(DB)
    db.execute("CREATE TABLE IF NOT EXISTS agents (id TEXT PRIMARY KEY, owner TEXT NOT NULL, lifecycle TEXT NOT NULL)")
    db.commit()
    return db

def require_admin(key):
    if not key or key != ADMIN:
        raise HTTPException(403, "Invalid lab admin key")

@app.get("/health")
def health():
    return {"ok": True, "mode": MODE}

@app.post("/agents/{agent_id}")
def register(agent_id: str, owner: str, x_lab_admin_key: str | None = Header(None)):
    if MODE != "registry": raise HTTPException(404)
    require_admin(x_lab_admin_key)
    if agent_id != "agent-demo": raise HTTPException(400, "Demo supports agent-demo only")
    with connection() as db:
        try: db.execute("INSERT INTO agents VALUES (?,?,?)", (agent_id, owner, "draft"))
        except sqlite3.IntegrityError: raise HTTPException(409, "Already registered")
    return {"agent_id": agent_id, "lifecycle": "draft"}

@app.post("/agents/{agent_id}/state/{state}")
def transition(agent_id: str, state: str, x_lab_admin_key: str | None = Header(None)):
    if MODE != "registry": raise HTTPException(404)
    require_admin(x_lab_admin_key)
    if state not in ("active", "suspended", "retired"): raise HTTPException(400, "Invalid state")
    with connection() as db:
        row = db.execute("SELECT lifecycle FROM agents WHERE id=?", (agent_id,)).fetchone()
        if not row: raise HTTPException(404, "Not registered")
        current = row[0]
        valid = {"draft": ["active"], "active": ["suspended", "retired"], "suspended": ["active", "retired"], "retired": []}
        if state not in valid[current]: raise HTTPException(409, "Invalid transition")
        db.execute("UPDATE agents SET lifecycle=? WHERE id=?", (state, agent_id))
    return {"agent_id": agent_id, "lifecycle": state}

@app.get("/internal/agents/{agent_id}")
def lookup(agent_id: str):
    if MODE != "registry": raise HTTPException(404)
    with connection() as db:
        row = db.execute("SELECT owner,lifecycle FROM agents WHERE id=?", (agent_id,)).fetchone()
    if not row: raise HTTPException(404, "Not registered")
    return {"agent_id": agent_id, "owner": row[0], "lifecycle": row[1]}

def authenticate_agent(token):
    jwks = PyJWKClient(os.environ["JWKS_URL"], timeout=3)
    signing_key = jwks.get_signing_key_from_jwt(token)
    claims = jwt.decode(token, signing_key.key, algorithms=["RS256"],
                        audience=os.environ["EXPECTED_AUDIENCE"], issuer=os.environ["EXPECTED_ISSUER"],
                        options={"require": ["exp", "iss", "aud", "azp"]})
    identity = claims["azp"]
    if not isinstance(identity, str) or not identity.strip():
        raise ValueError("Invalid client identity")
    return identity


@app.api_route("/tools/records/{record_id}", methods=["GET", "DELETE"])
async def tool(record_id: str, request: Request, authorization: str | None = Header(None)):
    if MODE != "gateway":
        raise HTTPException(404)
    async with httpx.AsyncClient(timeout=3.0, trust_env=False) as client:
        return await enforce_record(
            record_id, request.method, authorization, authenticate=authenticate_agent, client=client,
            registry_url=os.getenv("REGISTRY_URL", ""), opa_url=os.getenv("OPA_URL", ""),
        )
