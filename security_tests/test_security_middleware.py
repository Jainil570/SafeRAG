"""
Unit tests for SecurityMiddleware.
"""

from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.security.middleware import SecurityMiddleware
from loguru import logger


def test_security_middleware_audit_logging():
    # Setup test app
    app = FastAPI()
    app.add_middleware(SecurityMiddleware)

    @app.get("/test-endpoint")
    def dummy_handler():
        return {"status": "ok"}

    # Intercept log entries to verify audit records are created
    captured_logs = []
    
    def custom_sink(message):
        captured_logs.append(message)

    # Register custom sink for security events
    sink_id = logger.add(
        custom_sink,
        filter=lambda r: r["extra"].get("security", False)
    )

    try:
        client = TestClient(app)
        response = client.get("/test-endpoint", headers={"User-Agent": "TestClientAgent"})
        
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}
        
        # Verify that audit log entry was captured
        assert len(captured_logs) > 0
        audit_log = captured_logs[0]
        assert "Audit:" in audit_log
        assert "Method=GET" in audit_log
        assert "Path=/test-endpoint" in audit_log
        assert "Status=200" in audit_log
        assert "UA=TestClientAgent" in audit_log

    finally:
        logger.remove(sink_id)
