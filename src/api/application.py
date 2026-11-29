"""
Application API - FastAPI application with realistic endpoints

This simulates a production application that the loop agent monitors.
Access Swagger UI at: http://localhost:8000/docs
Access ReDoc at: http://localhost:8000/redoc
"""

import os
import logging
from datetime import datetime
from typing import Optional, List
from pathlib import Path
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Query, Depends, BackgroundTasks
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
import uvicorn

# Ensure logs directory exists
LOG_DIR = Path(os.getenv("LOG_DIR", "logs"))
LOG_DIR.mkdir(parents=True, exist_ok=True)
LOG_FILE = LOG_DIR / os.getenv("LOG_FILE", "application.log")

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger("application")


# ============== Lifespan ==============

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
    logger.info("Application starting up...")
    yield
    logger.info("Application shutting down...")


# ============== App Instance ==============

app = FastAPI(
    title="Loop Engineering API",
    description="""
## Production Application API

This API simulates a production application that the Loop Engineering agent monitors.

### Features:
- **Calculator Service**: Mathematical operations
- **User Management**: User CRUD operations  
- **Inventory Service**: Product and pricing
- **Loop Control**: Manual trigger for the monitoring loop

### Testing Errors:
Use the endpoints to trigger various error scenarios that the loop agent will detect and fix.

### Swagger UI:
Interactive API documentation available at `/docs`
    """,
    version="1.0.0",
    lifespan=lifespan
)


# ============== Models ==============

class CalculationRequest(BaseModel):
    """Request model for calculations."""
    x: float = Field(..., description="First operand")
    y: float = Field(..., description="Second operand")
    operation: str = Field(default="divide", description="Operation: add, subtract, multiply, divide")

class CalculationResponse(BaseModel):
    """Response model for calculations."""
    x: float
    y: float
    operation: str
    result: float

class UserCreateRequest(BaseModel):
    """Request model for creating a user."""
    name: str = Field(..., min_length=1, max_length=100)
    email: str = Field(..., pattern=r'^[\w\.-]+@[\w\.-]+\.\w+$')
    age: int = Field(..., description="User age")

class UserResponse(BaseModel):
    """Response model for user data."""
    id: int
    name: str
    email: str
    age: int
    created_at: str

class DataProcessRequest(BaseModel):
    """Request model for data processing."""
    data: Optional[str] = Field(None, description="Data to process")
    
class InventoryItem(BaseModel):
    """Inventory item model."""
    item_id: str
    name: str
    price: float
    quantity: int

class LoopTriggerResponse(BaseModel):
    """Response for loop trigger."""
    status: str
    message: str
    triggered_at: str


# ============== Mock Data ==============

USERS_DB = [
    {"id": 1, "name": "Alice Johnson", "email": "alice@example.com", "age": 30, "created_at": "2024-01-01T00:00:00"},
    {"id": 2, "name": "Bob Smith", "email": "bob@example.com", "age": 25, "created_at": "2024-01-02T00:00:00"},
    {"id": 3, "name": "Charlie Brown", "email": "charlie@example.com", "age": 35, "created_at": "2024-01-03T00:00:00"},
]

INVENTORY_DB = {
    "laptop": {"item_id": "laptop", "name": "Laptop Pro", "price": 1299.99, "quantity": 50},
    "mouse": {"item_id": "mouse", "name": "Wireless Mouse", "price": 29.99, "quantity": 200},
    "keyboard": {"item_id": "keyboard", "name": "Mechanical Keyboard", "price": 149.99, "quantity": 75},
}


# ============== Health Endpoints ==============

@app.get("/", tags=["Health"])
def root():
    """Health check endpoint."""
    logger.info("Health check OK")
    return {
        "status": "healthy",
        "service": "loop-engineering-api",
        "timestamp": datetime.now().isoformat(),
        "docs": "/docs"
    }

@app.get("/health", tags=["Health"])
def health_check():
    """Detailed health check."""
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "checks": {
            "api": "ok",
            "logging": "ok",
            "log_file": str(LOG_FILE)
        }
    }


# ============== Calculator Service ==============

@app.get("/api/v1/calculator/divide", tags=["Calculator"], response_model=CalculationResponse)
def divide_numbers(
    x: float = Query(..., description="Dividend"),
    y: float = Query(..., description="Divisor")
):
    """
    Divide two numbers.
    
    ⚠️ **Known Issue**: No validation for division by zero.
    """
    logger.info(f"Calculator: {x} / {y}")
    
    # BUG: No check for y=0, will cause ZeroDivisionError
    result = x / y
    
    logger.info(f"Calculator result: {result}")
    return CalculationResponse(x=x, y=y, operation="divide", result=result)


@app.post("/api/v1/calculator/calculate", tags=["Calculator"], response_model=CalculationResponse)
def calculate(request: CalculationRequest):
    """
    Perform calculation based on operation type.
    
    Supported operations: add, subtract, multiply, divide
    """
    logger.info(f"Calculator: {request.x} {request.operation} {request.y}")
    
    if request.operation == "add":
        result = request.x + request.y
    elif request.operation == "subtract":
        result = request.x - request.y
    elif request.operation == "multiply":
        result = request.x * request.y
    elif request.operation == "divide":
        # BUG: No check for y=0
        result = request.x / request.y
    else:
        raise HTTPException(status_code=400, detail=f"Unknown operation: {request.operation}")
    
    return CalculationResponse(x=request.x, y=request.y, operation=request.operation, result=result)


# ============== User Service ==============

@app.get("/api/v1/users", tags=["Users"], response_model=List[UserResponse])
def list_users():
    """List all users."""
    logger.info("Listing all users")
    return USERS_DB


@app.get("/api/v1/users/{user_id}", tags=["Users"], response_model=UserResponse)
def get_user(user_id: int):
    """
    Get user by ID.
    
    ⚠️ **Known Issue**: No bounds checking on user_id.
    """
    logger.info(f"Getting user: {user_id}")
    
    # BUG: No bounds checking, will raise IndexError for invalid IDs
    # Using user_id directly as index (bad practice)
    user = USERS_DB[user_id]
    
    logger.info(f"Found user: {user['name']}")
    return user


@app.post("/api/v1/users", tags=["Users"], response_model=UserResponse)
def create_user(request: UserCreateRequest):
    """
    Create a new user.
    
    ⚠️ **Known Issue**: No validation for negative age.
    """
    logger.info(f"Creating user: {request.name}")
    
    # BUG: No validation for negative age
    new_user = {
        "id": len(USERS_DB) + 1,
        "name": request.name,
        "email": request.email,
        "age": request.age,  # Could be negative!
        "created_at": datetime.now().isoformat()
    }
    
    USERS_DB.append(new_user)
    logger.info(f"Created user with ID: {new_user['id']}")
    return new_user


# ============== Inventory Service ==============

@app.get("/api/v1/inventory/{item_id}", tags=["Inventory"], response_model=InventoryItem)
def get_inventory_item(item_id: str):
    """
    Get inventory item by ID.
    
    ⚠️ **Known Issue**: No check if item_id exists.
    """
    logger.info(f"Getting inventory item: {item_id}")
    
    # BUG: No check if item_id exists, will raise KeyError
    item = INVENTORY_DB[item_id]
    
    return item


@app.get("/api/v1/inventory/{item_id}/price", tags=["Inventory"])
def get_item_price(item_id: str, quantity: int = 1):
    """
    Calculate price for item quantity.
    
    ⚠️ **Known Issue**: No validation for item existence.
    """
    logger.info(f"Calculating price for {quantity}x {item_id}")
    
    # BUG: No check if item_id exists
    unit_price = INVENTORY_DB[item_id]["price"]
    total = unit_price * quantity
    
    return {
        "item_id": item_id,
        "unit_price": unit_price,
        "quantity": quantity,
        "total_price": total
    }


# ============== Data Processing Service ==============

@app.post("/api/v1/data/process", tags=["Data Processing"])
def process_data(request: DataProcessRequest):
    """
    Process incoming data.
    
    ⚠️ **Known Issue**: No null check before calling string methods.
    """
    logger.info(f"Processing data: {request.data}")
    
    # BUG: data might be None, will raise AttributeError
    processed = request.data.upper()
    word_count = len(request.data.split())
    
    return {
        "original": request.data,
        "processed": processed,
        "word_count": word_count,
        "processed_at": datetime.now().isoformat()
    }


# ============== Loop Control ==============

# Global reference to loop executor (set by main.py)
_loop_executor = None

def set_loop_executor(executor):
    """Set the loop executor reference."""
    global _loop_executor
    _loop_executor = executor

def get_loop_executor():
    """Get the loop executor."""
    return _loop_executor


@app.post("/api/v1/loop/trigger", tags=["Loop Control"], response_model=LoopTriggerResponse)
async def trigger_loop_manually(background_tasks: BackgroundTasks):
    """
    Manually trigger the loop agent.
    
    This runs the loop immediately instead of waiting for the scheduled interval.
    Useful for testing or when you want to process logs right away.
    
    The loop runs in the background and returns immediately.
    """
    logger.info("Manual loop trigger requested")
    
    executor = get_loop_executor()
    
    if executor is None:
        raise HTTPException(
            status_code=503,
            detail="Loop executor not initialized. Start the application with loop enabled."
        )
    
    # Check if already running
    if executor.state_manager.is_locked():
        return LoopTriggerResponse(
            status="already_running",
            message="Loop is already running. Please wait for it to complete.",
            triggered_at=datetime.now().isoformat()
        )
    
    # Run in background
    background_tasks.add_task(executor.execute_loop)
    
    return LoopTriggerResponse(
        status="triggered",
        message="Loop execution started in background",
        triggered_at=datetime.now().isoformat()
    )


@app.get("/api/v1/loop/status", tags=["Loop Control"])
def get_loop_status():
    """
    Get current loop agent status.
    
    Returns information about the loop state, processed issues, and statistics.
    """
    executor = get_loop_executor()
    
    if executor is None:
        return {
            "status": "not_initialized",
            "message": "Loop executor not initialized"
        }
    
    stats = executor.get_stats()
    
    return {
        "status": "running" if stats.get("is_locked") else "idle",
        "statistics": stats,
        "last_run": executor.last_run.isoformat() if executor.last_run else None
    }


@app.get("/api/v1/loop/history", tags=["Loop Control"])
def get_processed_issues():
    """
    Get history of processed issues.
    
    Returns list of issues that have been analyzed and processed.
    """
    executor = get_loop_executor()
    
    if executor is None:
        return {"issues": [], "message": "Loop executor not initialized"}
    
    issues = executor.state_manager.get_processed_issues()
    
    return {
        "count": len(issues),
        "issues": issues
    }


# ============== Error Handlers ==============

@app.exception_handler(ZeroDivisionError)
async def zero_division_handler(request, exc):
    """Handle ZeroDivisionError."""
    import traceback
    import sys
    
    # Get full traceback with file paths
    exc_type, exc_value, exc_tb = sys.exc_info()
    tb_lines = traceback.format_exception(exc_type, exc_value, exc_tb)
    full_traceback = ''.join(tb_lines)
    
    logger.error(f"ZeroDivisionError: {exc}\nTraceback:\n{full_traceback}")
    return JSONResponse(
        status_code=500,
        content={"error": "ZeroDivisionError", "detail": "Division by zero", "path": str(request.url)}
    )

@app.exception_handler(KeyError)
async def key_error_handler(request, exc):
    """Handle KeyError."""
    import traceback
    import sys
    
    exc_type, exc_value, exc_tb = sys.exc_info()
    tb_lines = traceback.format_exception(exc_type, exc_value, exc_tb)
    full_traceback = ''.join(tb_lines)
    
    logger.error(f"KeyError: {exc}\nTraceback:\n{full_traceback}")
    return JSONResponse(
        status_code=404,
        content={"error": "KeyError", "detail": f"Key not found: {exc}", "path": str(request.url)}
    )

@app.exception_handler(IndexError)
async def index_error_handler(request, exc):
    """Handle IndexError."""
    import traceback
    import sys
    
    exc_type, exc_value, exc_tb = sys.exc_info()
    tb_lines = traceback.format_exception(exc_type, exc_value, exc_tb)
    full_traceback = ''.join(tb_lines)
    
    logger.error(f"IndexError: {exc}\nTraceback:\n{full_traceback}")
    return JSONResponse(
        status_code=404,
        content={"error": "IndexError", "detail": "Index out of range", "path": str(request.url)}
    )

@app.exception_handler(AttributeError)
async def attribute_error_handler(request, exc):
    """Handle AttributeError."""
    import traceback
    import sys
    
    exc_type, exc_value, exc_tb = sys.exc_info()
    tb_lines = traceback.format_exception(exc_type, exc_value, exc_tb)
    full_traceback = ''.join(tb_lines)
    
    logger.error(f"AttributeError: {exc}\nTraceback:\n{full_traceback}")
    return JSONResponse(
        status_code=500,
        content={"error": "AttributeError", "detail": str(exc), "path": str(request.url)}
    )

@app.exception_handler(Exception)
async def general_exception_handler(request, exc):
    """Handle uncaught exceptions."""
    import traceback
    import sys
    
    exc_type, exc_value, exc_tb = sys.exc_info()
    tb_lines = traceback.format_exception(exc_type, exc_value, exc_tb)
    full_traceback = ''.join(tb_lines)
    
    logger.error(f"Unhandled exception: {type(exc).__name__}: {exc}\nTraceback:\n{full_traceback}")
    return JSONResponse(
        status_code=500,
        content={"error": type(exc).__name__, "detail": str(exc), "path": str(request.url)}
    )


# ============== Main ==============

def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the API server."""
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║                 🚀 Loop Engineering API                      ║
╠══════════════════════════════════════════════════════════════╣
║                                                              ║
║   Server:     http://{host}:{port:<24}             ║
║   Swagger UI: http://{host}:{port}/docs{' '*20}             ║
║   ReDoc:      http://{host}:{port}/redoc{' '*19}             ║
║                                                              ║
║   Log File:   {str(LOG_FILE):<42} ║
║                                                              ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    import os
    host = os.getenv("API_HOST", "0.0.0.0")
    port = int(os.getenv("API_PORT", "8000"))
    run_server(host, port)
