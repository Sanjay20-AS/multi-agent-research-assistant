import asyncio
import json
import os
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from dotenv import load_dotenv

# Ensure we are in the directory of the script to find .env properly
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env"))

# Reconfigure stdout to support UTF-8 emojis on Windows
try:
    sys.stdout.reconfigure(encoding='utf-8')
except AttributeError:
    pass

async def run_client_tests():
    # Define server parameters to run the mcp_server.py
    server_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "mcp_server.py")
    server_params = StdioServerParameters(
        command="uv",
        args=["run", "python", server_path],
        env=os.environ.copy()
    )
    
    success_count = 0
    output_data = None
    page_data = None
    fact_check_data = None
    pdf_path = None
    
    print("Connecting to local MCP server...")
    async with stdio_client(server_params) as (read, write):
        async with ClientSession(read, write) as session:
            # Initialize connection
            await session.initialize()
            
            # Step 1: Call web_search
            try:
                resp = await session.call_tool("web_search", {
                    "query": "artificial intelligence in healthcare 2025",
                    "num_results": 5
                })
                
                is_err = getattr(resp, 'isError', getattr(resp, 'is_error', False))
                if not resp.content or is_err:
                    error_msg = resp.content[0].text if resp.content else "Unknown error"
                    print(f"❌ web_search failed: {error_msg}")
                    return
                
                output_str = resp.content[0].text
                output_data = json.loads(output_str)
                
                # Check if Serper API returned an error internally
                if "error" in output_data:
                    print(f"❌ web_search: Serper API error: {output_data['error']}")
                    return
                    
                print(f"✅ web_search: {output_str[:200]}...")
                success_count += 1
            except Exception as e:
                print(f"❌ web_search: {str(e)}")
                return
                
            # Step 2: Call fetch_page
            results = output_data.get("results", [])
            if not results:
                print("❌ fetch_page: No search results returned from step 1 to fetch.")
                return
                
            top_url = results[0].get("url")
            if not top_url:
                print("❌ fetch_page: No URL found in the top search result.")
                return
                
            try:
                resp = await session.call_tool("fetch_page", {
                    "url": top_url
                })
                
                is_err = getattr(resp, 'isError', getattr(resp, 'is_error', False))
                if not resp.content or is_err:
                    error_msg = resp.content[0].text if resp.content else "Unknown error"
                    print(f"❌ fetch_page failed: {error_msg}")
                    return
                
                output_str = resp.content[0].text
                page_data = json.loads(output_str)
                
                if "error" in page_data:
                    print(f"❌ fetch_page: Page fetch error: {page_data['error']}")
                    return
                    
                print(f"✅ fetch_page: {output_str[:200]}...")
                success_count += 1
            except Exception as e:
                print(f"❌ fetch_page: {str(e)}")
                return
                
            # Step 3: Call fact_check
            sources = []
            for r in results:
                sources.append({
                    "title": r.get("title", ""),
                    "url": r.get("url", ""),
                    "snippet": r.get("snippet", "")
                })
            if page_data:
                sources.append({
                    "title": page_data.get("title", ""),
                    "url": top_url,
                    "snippet": page_data.get("cleaned_body_text", page_data.get("cleaned body text", ""))[:1500]
                })
                
            try:
                resp = await session.call_tool("fact_check", {
                    "claim": "AI can diagnose diseases more accurately than doctors",
                    "sources": sources
                })
                
                is_err = getattr(resp, 'isError', getattr(resp, 'is_error', False))
                if not resp.content or is_err:
                    error_msg = resp.content[0].text if resp.content else "Unknown error"
                    print(f"❌ fact_check failed: {error_msg}")
                    return
                
                output_str = resp.content[0].text
                fact_check_data = json.loads(output_str)
                
                # Check for Gemini runtime error
                if "explanation" in fact_check_data and ("Failed to execute" in fact_check_data.get("explanation", "") or "API key not valid" in fact_check_data.get("explanation", "")):
                    print(f"❌ fact_check: Gemini error: {fact_check_data['explanation']}")
                    return
                    
                print(f"✅ fact_check: {output_str[:200]}...")
                success_count += 1
            except Exception as e:
                print(f"❌ fact_check: {str(e)}")
                return
                
            # Step 4: Call export_report
            mock_report = {
                "title": "AI in Healthcare: Diagnostic Credibility Report",
                "summary": f"This report assesses the accuracy of AI in diagnosing diseases. Verdict: {fact_check_data.get('verdict')}. Confidence: {fact_check_data.get('confidence_score')}.",
                "sections": [
                    {
                        "title": "Summary of Findings",
                        "content": fact_check_data.get("explanation", "")
                    },
                    {
                        "title": "Top Source Content Fetched",
                        "content": (page_data.get("cleaned_body_text", page_data.get("cleaned body text", ""))[:500] + "...") if page_data else "No content fetched."
                    }
                ],
                "citations": [
                    {
                        "title": s.get("title", ""),
                        "url": s.get("url", ""),
                        "score": fact_check_data.get("confidence_score") if s.get("url") in fact_check_data.get("supporting_sources", []) else 0.5,
                        "verdict": fact_check_data.get("verdict") if s.get("url") in fact_check_data.get("supporting_sources", []) else "unverified"
                    } for s in sources[:3]
                ]
            }
            
            try:
                resp = await session.call_tool("export_report", {
                    "topic": "AI in Healthcare",
                    "report": mock_report
                })
                
                is_err = getattr(resp, 'isError', getattr(resp, 'is_error', False))
                if not resp.content or is_err:
                    error_msg = resp.content[0].text if resp.content else "Unknown error"
                    print(f"❌ export_report failed: {error_msg}")
                    return
                
                output_str = resp.content[0].text
                # strip out any JSON quotes around the string path
                pdf_path = json.loads(output_str) if output_str.startswith('"') else output_str.strip('"')
                print(f"✅ export_report: {output_str[:200]}...")
                success_count += 1
            except Exception as e:
                print(f"❌ export_report: {str(e)}")
                return
                
            # Print Summary
            print("\n================ SUMMARY ================")
            print(f"Verdict: {fact_check_data.get('verdict')}")
            print(f"Confidence Score: {fact_check_data.get('confidence_score')}")
            print(f"PDF Path: {pdf_path}")
            print(f"Total tools called successfully out of 4: {success_count}/4")
            print("=========================================")

if __name__ == "__main__":
    asyncio.run(run_client_tests())
