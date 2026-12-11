
from fastapi import FastAPI

from src.auth.logging_config import configure_logging
from src.routes.admin_routes import router as admin_router
from src.routes.message_route import router as messages_router
from src.routes.session_routes import router as sessions_router
from src.storage.store_initalization import initialize_stores

# Configure logging
configure_logging()

# Create FastAPI application
application = FastAPI(
    title="Order Support Agent",
    version="1.0.0",
)

# Initialize JSON stores
initialize_stores(application)

# Register API routes
application.include_router(sessions_router)
application.include_router(messages_router)
application.include_router(admin_router)
