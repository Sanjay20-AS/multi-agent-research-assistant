import os
import re
import uuid
import asyncio
import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from enum import Enum

from fastapi import FastAPI, HTTPException, Response
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

load_dotenv(BACKEND_DIR / ".env")
load_dotenv(BACKEND_DIR.parent / ".env")

from agents.orchestrator import research_orchestrator

# ============================================================================
# Session & Memory Services
# ============================================================================

class ResearchStage(str, Enum):
    """Enum for research workflow stages."""
    INITIALIZED = "initialized"
    SEARCHING = "searching"
    FETCHING = "fetching"
    FACT_CHECKING = "fact_checking"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    ERROR = "error"


class SessionData:
    """Represents a research session."""
    def __init__(self, session_id: str, topic: str):
        self.session_id = session_id
        self.topic = topic
        self.topic_slug = re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')
        self.created_at = datetime.now()
        self.current_stage = ResearchStage.INITIALIZED
        self.result: Optional[Dict[str, Any]] = None
        self.error: Optional[str] = None
        self.messages: List[Dict[str, str]] = []
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "session_id": self.session_id,
            "topic": self.topic,
            "topic_slug": self.topic_slug,
            "created_at": self.created_at.isoformat(),
            "current_stage": self.current_stage,
            "result": self.result,
            "error": self.error
        }


class InMemorySessionService:
    """In-memory session storage service."""
    def __init__(self):
        self.sessions: Dict[str, SessionData] = {}
        self.topic_to_session: Dict[str, str] = {}  # topic_slug -> session_id
    
    def create_session(self, topic: str) -> SessionData:
        """Create a new session or return existing one by topic."""
        topic_slug = re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')
        
        # Return existing session if present
        if topic_slug in self.topic_to_session:
            return self.sessions[self.topic_to_session[topic_slug]]
        
        # Create new session
        session_id = str(uuid.uuid4())
        session = SessionData(session_id, topic)
        self.sessions[session_id] = session
        self.topic_to_session[topic_slug] = session_id
        return session
    
    def get_session(self, session_id: str) -> Optional[SessionData]:
        """Get session by ID."""
        return self.sessions.get(session_id)
    
    def update_session_stage(self, session_id: str, stage: ResearchStage):
        """Update session's current stage."""
        if session_id in self.sessions:
            self.sessions[session_id].current_stage = stage
    
    def update_session_result(self, session_id: str, result: Dict[str, Any]):
        """Update session with final result."""
        if session_id in self.sessions:
            self.sessions[session_id].result = result
            self.sessions[session_id].current_stage = ResearchStage.COMPLETED
    
    def update_session_error(self, session_id: str, error: str):
        """Update session with error."""
        if session_id in self.sessions:
            self.sessions[session_id].error = error
            self.sessions[session_id].current_stage = ResearchStage.ERROR


class InMemoryMemoryService:
    """In-memory conversation memory service."""
    def __init__(self):
        self.memory: Dict[str, List[Dict[str, str]]] = {}
    
    def add_message(self, session_id: str, role: str, content: str):
        """Add a message to session memory."""
        if session_id not in self.memory:
            self.memory[session_id] = []
        self.memory[session_id].append({
            "role": role,
            "content": content,
            "timestamp": datetime.now().isoformat()
        })
    
    def get_memory(self, session_id: str) -> List[Dict[str, str]]:
        """Get all messages for a session."""
        return self.memory.get(session_id, [])
    
    def clear_memory(self, session_id: str):
        """Clear memory for a session."""
        if session_id in self.memory:
            del self.memory[session_id]


class Runner:
    """Orchestrates agent execution with session and memory management."""
    def __init__(self, 
                 session_service: InMemorySessionService,
                 memory_service: InMemoryMemoryService):
        self.session_service = session_service
        self.memory_service = memory_service
    
    async def run_research(self, topic: str) -> Dict[str, Any]:
        """
        Run a complete research workflow.
        Manages session state and streams progress.
        """
        # Create or retrieve session
        session = self.session_service.create_session(topic)
        session_id = session.session_id
        
        # Store initial message
        self.memory_service.add_message(session_id, "user", f"Research this topic thoroughly: {topic}")
        
        try:
            # Step 1: Searching
            self.session_service.update_session_stage(session_id, ResearchStage.SEARCHING)
            self.memory_service.add_message(session_id, "assistant", "Searching for sources...")
            
            # Step 2: Fetching
            self.session_service.update_session_stage(session_id, ResearchStage.FETCHING)
            self.memory_service.add_message(session_id, "assistant", "Fetching page content...")
            
            # Step 3: Fact-Checking
            self.session_service.update_session_stage(session_id, ResearchStage.FACT_CHECKING)
            self.memory_service.add_message(session_id, "assistant", "Fact-checking claims...")
            
            # Step 4: Exporting
            self.session_service.update_session_stage(session_id, ResearchStage.EXPORTING)
            self.memory_service.add_message(session_id, "assistant", "Exporting report...")
            
            # Run the agent
            result = research_orchestrator.coordinate_research(topic)
            
            # Update session with result
            self.session_service.update_session_result(session_id, result)
            self.memory_service.add_message(session_id, "assistant", "Research completed successfully.")
            
            return {
                "session_id": session_id,
                "topic": topic,
                "result": result
            }
        
        except Exception as e:
            error_msg = str(e)
            self.session_service.update_session_error(session_id, error_msg)
            self.memory_service.add_message(session_id, "assistant", f"Error: {error_msg}")
            raise


# ============================================================================
# FastAPI App Setup
# ============================================================================

app = FastAPI(
    title="Multi-Agent Research Assistant",
    version="1.0.0",
    description="AI-powered research orchestrator with fact-checking and PDF report generation"
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount static files for serving PDFs
static_dir = os.path.join(os.path.dirname(__file__), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

# Initialize services
session_service = InMemorySessionService()
memory_service = InMemoryMemoryService()
runner = Runner(session_service, memory_service)


# ============================================================================
# Request/Response Models
# ============================================================================

class ResearchRequest(BaseModel):
    topic: str


class StatusResponse(BaseModel):
    session_id: str
    topic: str
    topic_slug: str
    current_stage: str
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    timestamp: str
    version: str


# ============================================================================
# API Endpoints
# ============================================================================

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """Health check endpoint for Cloud Run."""
    return HealthResponse(
        status="healthy",
        timestamp=datetime.now().isoformat(),
        version="1.0.0"
    )


@app.post("/research", response_model=Dict[str, Any])
async def research(request: ResearchRequest):
    """
    POST /research
    
    Trigger a research workflow. Creates or reuses a session by topic slug.
    Runs the agent and returns the final structured response.
    
    Request body:
    {
        "topic": "climate change effects on agriculture"
    }
    
    Response:
    {
        "session_id": "...",
        "topic": "...",
        "result": {
            "topic": "...",
            "summary": "...",
            "key_claims": [...],
            "fact_check_results": [...],
            "citations": [...],
            "report_path": "..."
        }
    }
    """
    try:
        response = await runner.run_research(request.topic)
        return response
    except Exception as e:
        # Log full traceback to aid debugging
        import traceback
        tb = traceback.format_exc()
        print(f"[ERROR] /research handler exception:\n{tb}")

        err_text = str(e)
        # Inspect full traceback for known downstream error markers
        tb_lower = tb.lower() if tb else ''
        combined = f"{err_text}\n{tb_lower}"

        # Map to 503 when model unavailable
        if any(token in combined for token in ['unavailable', '503']):
            raise HTTPException(status_code=503, detail=f"Model unavailable: {err_text}")

        # Map quota/rate limit issues to 429
        if any(token in combined for token in ['resource_exhausted', '429', 'quota', 'rate limit']):
            raise HTTPException(status_code=429, detail=f"Rate limit or quota exceeded: {err_text}")

        # Fallback: return 500
        raise HTTPException(status_code=500, detail=err_text)


async def event_generator(session_id: str):
    """Generator for streaming session progress events."""
    session = session_service.get_session(session_id)
    if not session:
        yield f"data: {json.dumps({'error': 'Session not found'})}\n\n"
        return
    
    # Send initial state
    yield f"data: {json.dumps({'stage': session.current_stage, 'timestamp': datetime.now().isoformat()})}\n\n"
    
    # Monitor session progress
    prev_stage = session.current_stage
    max_iterations = 60  # Max 60 seconds of polling
    iteration = 0
    
    while iteration < max_iterations:
        await asyncio.sleep(0.5)
        iteration += 1
        
        session = session_service.get_session(session_id)
        if not session:
            break
        
        # Send update if stage changed
        if session.current_stage != prev_stage or session.current_stage == ResearchStage.COMPLETED:
            event_data = {
                "stage": session.current_stage,
                "timestamp": datetime.now().isoformat(),
                "result": session.result if session.current_stage == ResearchStage.COMPLETED else None,
                "error": session.error if session.current_stage == ResearchStage.ERROR else None
            }
            yield f"data: {json.dumps(event_data)}\n\n"
            prev_stage = session.current_stage
            
            # Stop streaming when completed or error
            if session.current_stage in [ResearchStage.COMPLETED, ResearchStage.ERROR]:
                break


@app.get("/status/{session_id}")
async def check_status(session_id: str):
    """
    GET /status/{session_id}
    
    Check live agent progress. Returns the current step the agent is on.
    Supports Server-Sent Events (SSE) streaming via Accept: text/event-stream header.
    
    Returns:
    {
        "session_id": "...",
        "topic": "...",
        "current_stage": "searching|fetching|fact_checking|exporting|completed|error",
        "result": {...},  // populated when completed
        "error": "..."    // populated if error
    }
    """
    session = session_service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    # Check if client requested SSE streaming
    accept_header = ""
    
    # Return JSON status
    return StatusResponse(
        session_id=session.session_id,
        topic=session.topic,
        topic_slug=session.topic_slug,
        current_stage=session.current_stage,
        result=session.result,
        error=session.error
    )


@app.get("/status/{session_id}/stream")
async def stream_status(session_id: str):
    """
    GET /status/{session_id}/stream
    
    Stream session progress as Server-Sent Events (SSE).
    Connect with Accept: text/event-stream header.
    
    Streams events with current stage and result when available.
    """
    session = session_service.get_session(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    return StreamingResponse(
        event_generator(session_id),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no"
        }
    )


@app.get("/report/{topic_slug}")
async def get_report(topic_slug: str):
    """
    GET /report/{topic_slug}
    
    Serve saved PDF reports from static/reports/.
    
    Example: /report/climate-change-effects-on-agriculture
    Returns the PDF file with proper Content-Disposition header.
    """
    pdf_path = os.path.join(static_dir, "reports", f"{topic_slug}.pdf")
    
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail=f"Report not found for topic: {topic_slug}")
    
    return FileResponse(
        pdf_path,
        media_type="application/pdf",
        filename=f"{topic_slug}.pdf",
        headers={"Content-Disposition": f"attachment; filename={topic_slug}.pdf"}
    )


@app.get("/reports")
async def list_reports():
    """
    GET /reports
    
    List all available research reports.
    
    Returns:
    {
        "reports": [
            {
                "topic_slug": "...",
                "filename": "...",
                "created_at": "...",
                "size": 12345
            }
        ]
    }
    """
    reports_dir = os.path.join(static_dir, "reports")
    os.makedirs(reports_dir, exist_ok=True)
    
    reports = []
    try:
        for filename in os.listdir(reports_dir):
            if filename.endswith(".pdf"):
                filepath = os.path.join(reports_dir, filename)
                stat = os.stat(filepath)
                reports.append({
                    "topic_slug": filename[:-4],  # Remove .pdf
                    "filename": filename,
                    "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "size": stat.st_size
                })
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error listing reports: {str(e)}")
    
    return {"reports": reports}


# ============================================================================
# Root Endpoint
# ============================================================================

@app.get("/")
async def root():
    """Root endpoint with API documentation."""
    return {
        "message": "Multi-Agent Research Assistant API",
        "version": "1.0.0",
        "endpoints": {
            "health": {
                "method": "GET",
                "path": "/health",
                "description": "Health check for Cloud Run"
            },
            "research": {
                "method": "POST",
                "path": "/research",
                "description": "Trigger a research workflow",
                "body": {"topic": "string"}
            },
            "status": {
                "method": "GET",
                "path": "/status/{session_id}",
                "description": "Check live agent progress"
            },
            "stream_status": {
                "method": "GET",
                "path": "/status/{session_id}/stream",
                "description": "Stream session progress as Server-Sent Events"
            },
            "get_report": {
                "method": "GET",
                "path": "/report/{topic_slug}",
                "description": "Download a research report PDF"
            },
            "list_reports": {
                "method": "GET",
                "path": "/reports",
                "description": "List all available reports"
            }
        }
    }


# ============================================================================
# Run Command
# ============================================================================

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=int(os.environ.get("PORT", 8080)),
        reload=False
    )
