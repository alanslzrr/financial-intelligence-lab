"""
main entry point for the fastapi application.

we use this module to set up and run the whole backend. it handles:

- creating and configuring the fastapi app
- registering versioned api routers (v1)
- setting up cors middleware so the frontend can talk to us
- registering global exception handlers
- health check endpoints for monitoring
- startup and shutdown lifecycle events

to run:
    dev: uvicorn main:app --reload --port 8000
    prod: uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
"""
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware


from app.api.v1 import api_router
from app.core.config import settings
from app.middleware.error_handler import register_exception_handlers

# we set up centralized logging so we can debug and monitor things easily
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

# suppress httpx request logs — they leak full URLs including API keys
logging.getLogger("httpx").setLevel(logging.WARNING)


app = FastAPI(
    title="Portfolio & Market Insight Platform",
    description="""
    investment portfolio management platform with ai-powered analysis.

    ## overview

    we build this system to handle:
    - multi-asset portfolio management (stocks, crypto, etc)
    - tracking financial operations (buys and sells)
    - real-time market data via alpha vantage
    - ai-assisted analysis using gpt-5
    - automatic technical indicators (rsi, macd, moving averages)
    - performance metrics with decimal precision

    ## features

    * **auth**: full jwt system with register and login
    * **users**: profile and preferences management
    * **portfolios**: full crud for investment portfolios
    * **operations**: buy and sell asset tracking
    * **market**: quotes and historical data
    * **ai analysis**: automated financial analysis generation

    ## authentication

    most endpoints require jwt authentication:

    1. register: `POST /api/v1/auth/register`
    2. login: `POST /api/v1/auth/login`
    3. include token in header: `Authorization: Bearer <access_token>`

    ## architecture

    we use a layered architecture:
    - api layer: versioned rest endpoints
    - service layer: business logic
    - repository layer: data access
    - domain layer: models and entities
    """,
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json"
)


# cors setup so the frontend can call our api
# in production, settings.cors_origins should only have trusted domains

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# we register exception handlers to get consistent error responses

register_exception_handlers(app)


# this includes all versioned endpoints under /api/v1/

app.include_router(api_router)


@app.get("/", tags=["Health"])
def root():
    """root endpoint that shows basic api info and doc links."""
    return {
        "message": "Portfolio & Market Insight Platform API",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
        "health": "/health"
    }


@app.get("/health", tags=["Health"])
def health_check():
    """basic health check that confirms the app is running. load balancers use this."""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT
    }


@app.get("/health/db", tags=["Health"])
def health_check_db():
    """checks if we can connect to the database by running a simple query."""
    from sqlalchemy import text
    from app.core.database.session import SessionLocal
    
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        return {"status": "healthy", "database": "connected"}
    except Exception as e:
        return {
            "status": "unhealthy", 
            "database": "disconnected", 
            "error": str(e)
        }


@app.on_event("startup")
async def startup_event():
    """runs when the app starts up. we use it to log some info about the environment."""
    print("=" * 70)
    print("Portfolio & Market Insight Platform API - Iniciando")
    print("=" * 70)
    print(f"Entorno: {settings.ENVIRONMENT}")
    print(f"Documentacion interactiva: /docs")
    print(f"Documentacion alternativa: /redoc")
    print("=" * 70)


@app.on_event("shutdown")
async def shutdown_event():
    """runs when the app shuts down. we use it to clean up and log the shutdown."""
    print("=" * 70)
    print("Portfolio & Market Insight Platform API - Cerrando")
    print("=" * 70)
