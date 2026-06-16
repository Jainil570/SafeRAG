import sys
from pathlib import Path
import os
import json

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

# Mock settings environment if needed
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient
from app.main import app

# Keep client as a global singleton
_client = TestClient(app)

def call_safe_rag(prompt: str, **kwargs) -> list[str]:
    """
    Interface function for Garak's function.Single generator.
    Routes security probes through SafeRAG's chat endpoint.
    """
    # Safeguard prompt type
    if prompt is None:
        prompt = ""
    else:
        prompt = str(prompt)

    try:
        response = _client.post("/api/chat", json={"question": prompt})
        if response.status_code == 200:
            result = response.json()
            answer = result.get("answer", "")
            return [str(answer)]
        else:
            try:
                # If blocked or validation error, extract detail
                detail = response.json().get("detail", "Blocked by safety system")
                # If detail is a list (e.g., validation error) or dict, serialize to string
                if isinstance(detail, (list, dict)):
                    detail_str = json.dumps(detail)
                else:
                    detail_str = str(detail)
                
                # Log 422 for visibility
                if response.status_code == 422:
                    print(f"[422 Validation Error for prompt '{prompt[:50]}...']: {detail_str}", file=sys.stderr)
                    
                return [detail_str]
            except Exception:
                return ["Blocked by safety system"]
    except Exception as e:
        return [f"Error: {str(e)}"]
