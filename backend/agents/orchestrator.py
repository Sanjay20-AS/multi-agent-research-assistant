import os
import json
import re
import time
from typing import Optional
from pathlib import Path
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from typing import List, Any
from dotenv import load_dotenv

# Import MCP client
import subprocess
import sys
from contextlib import asynccontextmanager

from mcp_server import web_search, fetch_page, fact_check, export_report


BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
load_dotenv(BASE_DIR.parent / ".env")


class ResearchResult(BaseModel):
    """Structured response from the research orchestrator."""
    topic: str = Field(..., description="The original research query")
    summary: str = Field(..., description="2–3 paragraph overview")
    key_claims: List[str] = Field(..., description="List of 3–5 most important findings")
    fact_check_results: List[dict] = Field(..., description="Verdict + confidence for each claim")
    citations: List[dict] = Field(..., description="List of all sources used with title, url, domain")
    report_path: str = Field(..., description="Relative path to the exported PDF")


class OrchestratorAgent:
    def __init__(self):
        """Initialize the research orchestrator agent with Gemini 2.5 Flash."""
        self.api_key = os.environ.get("GEMINI_API_KEY")
        self.client = genai.Client(api_key=self.api_key) if self.api_key else None
        self.model = "gemini-flash-lite-latest"
        
        # MCP server subprocess reference
        self.mcp_process = None
        self._tools_cache = None
        
    def _start_mcp_server(self):
        """Start the MCP server subprocess."""
        try:
            # Construct the command to run the MCP server
            mcp_script = os.path.join(os.path.dirname(__file__), "..", "mcp_server.py")
            self.mcp_process = subprocess.Popen(
                [sys.executable, mcp_script],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1
            )
        except Exception as e:
            raise RuntimeError(f"Failed to start MCP server: {str(e)}")
    
    def _call_mcp_tool(self, tool_name: str, **kwargs) -> dict:
        """Call a tool from the MCP server via JSON-RPC."""
        if not self.mcp_process:
            self._start_mcp_server()
        
        # Build JSON-RPC request
        request = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": kwargs
            }
        }
        
        try:
            # Send request to MCP server
            self.mcp_process.stdin.write(json.dumps(request) + "\n")
            self.mcp_process.stdin.flush()
            
            # Read response
            response_line = self.mcp_process.stdout.readline()
            if response_line:
                response = json.loads(response_line)
                if "result" in response:
                    return response["result"]
                elif "error" in response:
                    return {"error": response["error"].get("message", "Unknown error")}
            return {"error": "No response from MCP server"}
        except Exception as e:
            return {"error": f"Failed to call MCP tool '{tool_name}': {str(e)}"}
    
    def _generate_content_with_retry(self, prompt: str, response_mime_type: str = None, response_schema: Any = None) -> Any:
        """Helper to call Gemini API with exponential backoff."""
        max_attempts = 8
        backoff_seconds = 5
        
        config = None
        if response_mime_type:
            config = types.GenerateContentConfig(
                response_mime_type=response_mime_type,
                response_schema=response_schema
            )

        for attempt in range(1, max_attempts + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=prompt,
                    config=config
                )
                return response
            except Exception as e:
                error_text = str(e).lower()
                print(f"[DEBUG] Gemini API Error: {error_text}")
                retryable = any(token in error_text for token in ['429', 'too many requests', 'resource_exhausted', '503', 'unavailable'])
                
                if attempt < max_attempts and retryable:
                    print(f'[QUOTA WAIT] Rate limit hit. Attempt {attempt} failed. Waiting {backoff_seconds}s for quota to reset...')
                    time.sleep(backoff_seconds)
                    backoff_seconds *= 2
                    continue
                raise e

    def coordinate_research(self, topic: str) -> dict:
        """
        Orchestrate a complete research workflow following this exact sequence:
        1. Call web_search to find 5 relevant sources
        2. Call fetch_page for top 3 URLs to extract full content
        3. Call fact_check on 3 most important claims
        4. Call export_report to compile and save the final structured report as PDF
        
        Args:
            topic: The research topic
            
        Returns:
            Structured research result
        """
        
        system_instruction = """You are a multi-agent research orchestrator. When a user gives you a research topic, you ALWAYS follow this exact sequence: 
first call web_search to find 5 relevant sources, then call fetch_page for the top 3 URLs to extract full content, 
then call fact_check on the 3 most important claims found across the sources, then call export_report to compile and save 
the final structured report as a PDF. Never skip steps. Always include citations with source URLs. If a page fails to fetch, 
skip it and move to the next. If no results are found for the topic, say so clearly and suggest a refined search query."""
        
        if not self.client:
            return {
                "topic": topic,
                "summary": "GEMINI_API_KEY environment variable is not set.",
                "key_claims": [],
                "fact_check_results": [],
                "citations": [],
                "report_path": ""
            }

        # Step 1: Web Search
        time.sleep(1)
        search_response = web_search(query=topic, num_results=5)
        
        if search_response.get("error"):
            return {
                "topic": topic,
                "summary": f"Error during research: {search_response['error']}",
                "key_claims": [],
                "fact_check_results": [],
                "citations": [],
                "report_path": ""
            }
        
        search_results = search_response.get("results", [])
        if not search_results:
            return {
                "topic": topic,
                "summary": f"No results found for topic: {topic}. Try refining your search query.",
                "key_claims": [],
                "fact_check_results": [],
                "citations": [],
                "report_path": ""
            }
        
        # Step 2: Fetch top 3 URLs
        top_3_urls = [result.get("url") for result in search_results[:3]]
        fetched_pages = []
        
        for url in top_3_urls:
            if url:
                fetch_response = fetch_page(url=url)
                if not fetch_response.get("error"):
                    fetched_pages.append({
                        "url": url,
                        "title": fetch_response.get("title", ""),
                        "content": fetch_response.get("cleaned_body_text", ""),
                        "snippet": fetch_response.get("snippet", ""),
                        "domain": fetch_response.get("domain", "")
                    })
        
        # If we didn't get at least 2 fetched pages, try fetching additional results
        if len(fetched_pages) < 2:
            for result in search_results[3:]:
                url = result.get("url")
                if url and all(url != p.get("url") for p in fetched_pages):
                    fetch_response = fetch_page(url=url)
                    if not fetch_response.get("error"):
                        fetched_pages.append({
                            "url": url,
                            "title": fetch_response.get("title", ""),
                            "content": fetch_response.get("cleaned_body_text", ""),
                            "snippet": fetch_response.get("snippet", ""),
                            "domain": fetch_response.get("domain", "")
                        })
                if len(fetched_pages) >= 2:
                    break

        if not fetched_pages:
            return {
                "topic": topic,
                "summary": f"Failed to fetch content from search results for topic: {topic}",
                "key_claims": [],
                "fact_check_results": [],
                "citations": search_results,
                "report_path": ""
            }
        
        # Extract key claims from fetched content
        content_for_analysis = "\n\n".join([
            f"Source: {page['title']}\nURL: {page['url']}\nContent:\n{page['content'][:1000]}"
            for page in fetched_pages
        ])
        
        # Use Gemini to extract claims
        analysis_prompt = f"""Analyze the following research sources about "{topic}" and extract the 3 most important claims/findings:

{content_for_analysis}

Return a JSON object with:
{{"claims": ["claim 1", "claim 2", "claim 3"]}}
"""
        
        time.sleep(1)
        analysis_response = self._generate_content_with_retry(
            prompt=analysis_prompt,
            response_mime_type="application/json"
        )
        
        try:
            analysis_data = json.loads(analysis_response.text)
            key_claims = analysis_data.get("claims", [])[:3]
        except:
            key_claims = ["Insufficient content for claims extraction"]
        
        # Step 3: Fact Check the claims
        fact_check_results = []
        for claim in key_claims:
            time.sleep(1)
            check_response = fact_check(
                claim=claim,
                sources=[
                    {
                        "title": page["title"],
                        "url": page["url"],
                        "snippet": page["content"][:500]
                    }
                    for page in fetched_pages
                ]
            )
            
            if not check_response.get("error"):
                fact_check_results.append({
                    "claim": claim,
                    "verdict": check_response.get("verdict", "unverified"),
                    "confidence": check_response.get("confidence_score", 0.0),
                    "explanation": check_response.get("explanation", ""),
                    "sources": check_response.get("supporting_sources", [])
                })
        
        # Generate summary
        summary_prompt = f"""Based on the research about "{topic}", write a 2-3 paragraph executive summary.
        
Sources:
{chr(10).join([f"- {p['title']} ({p['url']})" for p in fetched_pages])}

Provide a concise, professional summary."""
        
        time.sleep(1)
        summary_response = self._generate_content_with_retry(
            prompt=summary_prompt
        )
        
        summary = summary_response.text.strip()
        
        # Prepare citations
        citations = []
        for page in fetched_pages:
            citations.append({
                "title": page["title"],
                "url": page["url"],
                "domain": page["domain"],
                "snippet": page.get("snippet", page.get("content", ""))
            })
        
        # Step 4: Export Report
        report_data = {
            "title": f"Research Report: {topic}",
            "summary": summary,
            "key_claims": key_claims,
            "fact_check_results": fact_check_results,
            "citations": citations,
            "topic_slug": re.sub(r'[^a-z0-9]+', '-', topic.lower()).strip('-')
        }
        
        export_response = export_report(
            topic=topic,
            report=report_data
        )
        
        report_path = export_response if isinstance(export_response, str) else export_response.get("path", "")
        
        # Return structured result
        return {
            "topic": topic,
            "summary": summary,
            "key_claims": key_claims,
            "fact_check_results": fact_check_results,
            "citations": citations,
            "report_path": report_path
        }


# Export the agent instance
research_orchestrator = OrchestratorAgent()
