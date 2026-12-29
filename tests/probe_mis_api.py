import os
import httpx
from dotenv import load_dotenv

load_dotenv()

base_url = os.environ["MIS_API_BASE_URL"].rstrip("/")
user_id = os.environ["MIS_API_USER_ID"]
password = os.environ["MIS_API_PASSWORD"]
token_path = os.environ.get("MIS_API_TOKEN_PATH", "/api/token/generate")

def find_token(payload):
    if isinstance(payload, dict):
        for key in ("token", "access_token", "accessToken", "Token", "AccessToken", "jwt"):
            if key in payload and isinstance(payload[key], str):
                return key, payload[key]
        for nested in ("data", "result", "Data", "Result"):
            if isinstance(payload.get(nested), dict):
                found = find_token(payload[nested])
                if found[1]:
                    return f"{nested}.{found[0]}", found[1]
    return None, None

def preview(name, resp):
    print(f"\n=== {name} | HTTP {resp.status_code} ===")
    try:
        data = resp.json()
    except Exception:
        print(resp.text[:300])
        return
    if isinstance(data, list):
        print(f"type=list | count={len(data)}")
        if data:
            print("sample[0]:", data[0])
    elif isinstance(data, dict):
        print(f"type=dict | keys={list(data.keys())}")
        for k, v in data.items():
            if isinstance(v, list):
                print(f"  {k}: list(count={len(v)})")
                if v:
                    print(f"  {k}[0]:", v[0])
            else:
                print(f"  {k}: {type(v).__name__} = {str(v)[:120]}")
    else:
        print(type(data).__name__, str(data)[:200])

with httpx.Client(timeout=15.0) as client:
    tok_resp = client.post(
        f"{base_url}{token_path}",
        json={"UserID": user_id, "Password": password},
    )
    print(f"=== TOKEN | HTTP {tok_resp.status_code} ===")
    tok_json = tok_resp.json()
    print("token_response_keys:", list(tok_json.keys()) if isinstance(tok_json, dict) else type(tok_json).__name__)

    token_field, token = find_token(tok_json)
    print("detected_token_field:", token_field, "| length:", len(token) if token else 0)
    if not token:
        raise SystemExit("Could not find token field in response.")

    headers = {"Authorization": f"Bearer {token}"}
    preview("STORES", client.get(f"{base_url}/api/callingtree/stores", headers=headers))
    preview("USERS", client.get(f"{base_url}/api/callingtree/users", headers=headers))
