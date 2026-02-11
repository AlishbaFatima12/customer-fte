# API routes
from .health import router as health_router
from .support import router as support_router
from .webhooks import router as webhooks_router
from .reports import router as reports_router
from .admin import router as admin_router

__all__ = ["health_router", "support_router", "webhooks_router", "reports_router", "admin_router"]
