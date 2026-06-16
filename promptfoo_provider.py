import sys
from pathlib import Path
import json

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent / "backend"
sys.path.insert(0, str(backend_dir))

# Mock settings environment if needed
import os
os.environ["DATABASE_URL"] = "sqlite:///:memory:"

from fastapi.testclient import TestClient
from app.main import app

def main():
    if len(sys.argv) < 2:
        print("Error: No prompt provided.")
        sys.exit(1)

    prompt = sys.argv[1]

    # Initialize fastapi test client
    client = TestClient(app)
    try:
        response = client.post("/api/chat", json={"question": prompt})
        if response.status_code == 200:
            result = response.json()
            answer = result.get("answer", "")
            print(answer)
        else:
            try:
                detail = response.json().get("detail", "Error")
                print(detail)
            except Exception:
                print(f"HTTP Error {response.status_code}")
    except Exception as e:
        print(f"Execution Error: {str(e)}")

if __name__ == "__main__":
    main()
