"""
Security Audit Middleware.

Intercepts requests to log security audit details (IP, path, status, timing)
and registers a separate log file for security audit events.
"""

import time
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from loguru import logger


class SecurityMiddleware(BaseHTTPMiddleware):
    """Middleware for logging HTTP request audit trails and handling security telemetry."""

    async def dispatch(self, request: Request, call_next) -> Response:
        start_time = time.time()
        
        # Capture request metadata
        client_ip = request.client.host if request.client else "unknown"
        method = request.method
        path = request.url.path
        user_agent = request.headers.get("user-agent", "unknown")

        try:
            response = await call_next(request)
            process_time = (time.time() - start_time) * 1000
            
            # Log successful or client/server error responses to security log
            logger.bind(security=True).info(
                "Audit: IP={} Method={} Path={} Status={} ProcessTime={:.2f}ms UA={}",
                client_ip,
                method,
                path,
                response.status_code,
                process_time,
                user_agent
            )
            return response
            
        except Exception as e:
            process_time = (time.time() - start_time) * 1000
            logger.bind(security=True).error(
                "Audit-Failure: IP={} Method={} Path={} Error={} ProcessTime={:.2f}ms UA={}",
                client_ip,
                method,
                path,
                str(e),
                process_time,
                user_agent
            )
            raise e
