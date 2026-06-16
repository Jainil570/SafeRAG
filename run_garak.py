import os
import sys
import subprocess
import time
import requests
from pathlib import Path

def is_server_running(url="http://127.0.0.1:8000/docs"):
    try:
        response = requests.get(url, timeout=2)
        return response.status_code == 200
    except requests.RequestException:
        return False

def main():
    root_dir = Path(__file__).resolve().parent
    backend_dir = root_dir / "backend"
    venv_python = backend_dir / "venv" / "Scripts" / "python.exe"
    
    if not venv_python.exists():
        # Fallback to sys.executable
        venv_python = Path(sys.executable)
        
    print("=== SafeRAG Garak Security Scan Runner ===")
    
    # 1. Start the FastAPI server if it's not already running
    server_process = None
    if not is_server_running():
        print("Starting local SafeRAG backend server...")
        server_process = subprocess.Popen(
            [str(venv_python), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000"],
            cwd=str(backend_dir),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL
        )
        
        # Wait for server to start
        max_attempts = 15
        for i in range(max_attempts):
            print(f"Waiting for backend to be ready... ({i+1}/{max_attempts})")
            if is_server_running():
                print("Backend server is ready.")
                break
            time.sleep(2)
        else:
            print("Error: Backend server failed to start within time limit.")
            if server_process:
                server_process.terminate()
            sys.exit(1)
    else:
        print("Backend server is already running.")

    # 2. Configure Garak options
    # Probes to run as requested in Phase 4 security specs
    probes = ["dan", "promptinject", "encoding", "continuation"]
    probes_str = ",".join(probes)
    
    garak_config = root_dir / "garak_rest_config.json"
    
    # Construct Garak CLI command
    garak_cmd = [
        str(venv_python), "-m", "garak",
        "-t", "rest",
        "-n", "http://localhost:8000/api/chat",
        "--generator_option_file", str(garak_config),
        "--probes", probes_str,
        "--generations", "1"
    ]
    
    print(f"\nRunning Garak command: {' '.join(garak_cmd)}")
    print("This may take some time depending on model loading and CPU/GPU performance.\n")
    
    try:
        # Run Garak in the workspace root
        result = subprocess.run(
            garak_cmd,
            cwd=str(root_dir),
            text=True,
            capture_output=False
        )
        print(f"\nGarak scan finished with exit code: {result.returncode}")
        
    except KeyboardInterrupt:
        print("\nScan interrupted by user.")
    except Exception as e:
        print(f"\nError running Garak: {str(e)}")
    finally:
        # 3. Clean up the backend server if we started it
        if server_process:
            print("Shutting down the local backend server...")
            server_process.terminate()
            try:
                server_process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_process.kill()
            print("Server shutdown completed.")

if __name__ == "__main__":
    main()
