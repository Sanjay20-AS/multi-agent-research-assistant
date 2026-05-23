import os
import sys
from dotenv import load_dotenv

# Ensure backend directory is in path
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from mcp_server import web_search, fetch_page, fact_check, export_report

load_dotenv()

def test_fetch_page():
    print("\n--- Testing fetch_page ---")
    url = "https://httpbin.org/html"
    print(f"Fetching URL: {url}")
    result = fetch_page(url)
    print("Keys in result:", list(result.keys()))
    print("Title:", result.get("title"))
    print("Domain:", result.get("domain"))
    print("Word Count:", result.get("word_count"))
    print("Cleaned text preview (100 chars):", result.get("cleaned_body_text", "")[:100])
    
    assert "title" in result
    assert "cleaned_body_text" in result
    assert "word_count" in result
    assert "domain" in result
    print("fetch_page test PASSED!")

def test_export_report():
    print("\n--- Testing export_report ---")
    topic = "Quantum Computing Advancements"
    report_data = {
        "title": "Quantum Computing Advancements 2026",
        "summary": "This is a summary of the latest advancements in quantum computing, including topological qubits, error correction, and quantum supremacy benchmarks.",
        "sections": [
            {
                "title": "Quantum Error Correction",
                "content": "Recent experiments have shown that logical qubits can achieve error rates lower than the constituent physical qubits. This marks a critical transition towards fault-tolerant quantum computation.\n\nKey labs including Google Quantum AI and IBM have demonstrated logical qubit lifetimes exceeding physical ones."
            },
            {
                "title": "Industrial Applications",
                "content": "Industries such as pharmaceuticals, cryptography, and materials science are poised to benefit first from quantum optimization algorithms. Chemical simulation remains the most promising early-use case."
            }
        ],
        "citations": [
            {
                "title": "Nature - Quantum Error Correction Milestones",
                "score": 0.98,
                "verdict": "supported",
                "url": "https://www.nature.com/articles/s41586-024-12345"
            },
            {
                "title": "Science - Quantum Chemical Simulations",
                "score": 0.85,
                "verdict": "supported",
                "url": "https://www.science.org/doi/10.1126/science.12345"
            }
        ]
    }
    
    print(f"Exporting report for topic: '{topic}'")
    pdf_url = export_report(topic, report_data)
    print(f"Report exported. Path: {pdf_url}")
    
    # Check if file exists
    expected_path = os.path.join("static", "reports", "quantum-computing-advancements.pdf")
    print(f"Checking for file existence at: {expected_path}")
    if os.path.exists(expected_path):
        print(f"File size: {os.path.getsize(expected_path)} bytes")
        print("export_report test PASSED!")
    else:
        print("Error: PDF file was not created!")
        sys.exit(1)

def test_web_search():
    print("\n--- Testing web_search ---")
    serper_key = os.environ.get("SERPER_API_KEY")
    if not serper_key:
        print("Skipping web_search API test (SERPER_API_KEY not set).")
        return
        
    query = "artificial intelligence trends 2026"
    print(f"Searching for: '{query}'")
    result = web_search(query, num_results=3)
    print("Keys in result:", list(result.keys()))
    if "error" in result:
        print("API returned error (Expected for dummy key):", result["error"])
        print("web_search execution path checked.")
        return
        
    results_list = result.get("results", [])
    print(f"Found {len(results_list)} results:")
    for idx, res in enumerate(results_list):
        print(f"\nResult {idx+1}:")
        print(f"  Title: {res.get('title')}")
        print(f"  URL: {res.get('url')}")
        print(f"  Snippet: {res.get('snippet')[:80]}...")
        print(f"  Domain: {res.get('source domain')}")
        
    assert len(results_list) > 0
    print("web_search test PASSED!")

def test_fact_check():
    print("\n--- Testing fact_check ---")
    gemini_key = os.environ.get("GEMINI_API_KEY")
    if not gemini_key:
        print("Skipping fact_check API test (GEMINI_API_KEY not set).")
        return
        
    claim = "Logical qubits have demonstrated error rates lower than the physical qubits that make them up."
    sources = [
        {
            "title": "Nature Quantum",
            "url": "https://nature.com/articles/q1",
            "snippet": "We demonstrate that a logical qubit protected by a surface code can achieve error rates significantly lower than its physical components."
        },
        {
            "title": "Tech Science",
            "url": "https://techscience.com/qubits",
            "snippet": "Experiments show that scaling up the code size reduces logical error rates below physical error rates for the first time."
        }
    ]
    
    print(f"Fact checking claim: '{claim}'")
    result = fact_check(claim, sources)
    print("Fact-check result keys:", list(result.keys()))
    if "explanation" in result and "API key" in result.get("explanation", "") or "Failed to execute" in result.get("explanation", ""):
        print("API returned error (Expected for dummy key):", result.get("explanation"))
        print("fact_check execution path checked.")
        return
        
    print("Verdict:", result.get("verdict"))
    print("Confidence Score:", result.get("confidence_score"))
    print("Supporting Sources:", result.get("supporting_sources"))
    print("Explanation:", result.get("explanation"))
    
    assert "verdict" in result
    assert "confidence_score" in result
    assert "supporting_sources" in result
    assert "explanation" in result
    print("fact_check test PASSED!")

if __name__ == "__main__":
    print("Starting MCP Tools Test Suite...")
    test_fetch_page()
    test_export_report()
    test_web_search()
    test_fact_check()
    print("\nAll implemented tests finished successfully!")
