# Multi-Agent Research Assistant

A scalable multi-agent system designed to take a research topic as input, run specialized agents in coordination, and output a structured research report with citations and credibility scores.

## Architecture & Stack
- **Backend**: FastAPI
- **Agent Orchestration**: Google ADK (Orchestrator, Search, Summarizer, Fact-Checker, Writer)
- **Tools / Capabilities**: FastMCP (Web search, fetch page, fact-check, export)
- **AI Model**: Google Gemini 3.1 Pro (via `google-genai`)
- **Frontend**: React (Vite)
- **Deployment**: Docker, Google Cloud Run

## Directory Structure
- `backend/`: FastAPI application, ADK Agents, FastMCP server.
- `frontend/`: React components for UI interactions and real-time agent status.
- `docker-compose.yml`: Local orchestrator.

## Quick Start
1. Clone the repository and navigate into the project directory.
2. Copy `.env.example` to `.env` and provide your `GEMINI_API_KEY`.
3. Run the development environment:
   ```bash
   docker-compose up --build
   ```
4. Access the frontend at `http://localhost:5173` and backend API at `http://localhost:8000/docs`.

*Note: The backend prefers `uv` for dependency management.*
