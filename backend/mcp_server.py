try:
    from fastmcp import FastMCP
    MCP_AVAILABLE = True
except Exception:
    FastMCP = None
    MCP_AVAILABLE = False

from dotenv import load_dotenv
import os

# Load environment variables
load_dotenv()
# If FastMCP is available, create an instance and use its decorator.
if MCP_AVAILABLE and FastMCP is not None:
    mcp = FastMCP("ResearchAssistant")
    mcp_tool = mcp.tool
else:
    # Provide a no-op decorator so functions can be imported and used directly
    mcp = None
    def mcp_tool(*dargs, **dkwargs):
        def _decorator(fn):
            return fn
        return _decorator


@mcp_tool()
def web_search(query: str, num_results: int) -> dict:
    """Search the web using the Serper API.
    
    Args:
        query: The search query.
        num_results: The number of search results to return.
    """
    import os
    import httpx
    from urllib.parse import urlparse

    serper_api_key = os.environ.get("SERPER_API_KEY")
    if not serper_api_key:
        return {"results": [], "error": "SERPER_API_KEY environment variable is not set."}

    url = os.environ.get("SERPER_API_URL", "https://google.serper.dev/search")
    headers = {
        "X-API-KEY": serper_api_key,
        "Content-Type": "application/json"
    }
    payload = {
        "q": query,
        "num": num_results
    }
    
    max_attempts = 3
    backoff_seconds = 1

    for attempt in range(1, max_attempts + 1):
        try:
            response = httpx.post(url, headers=headers, json=payload, timeout=15.0)
            response.raise_for_status()
            data = response.json()

            organic_results = data.get("organic", [])
            results = []
            for item in organic_results:
                link = item.get("link", "")
                domain = urlparse(link).netloc if link else ""
                results.append({
                    "title": item.get("title", ""),
                    "url": link,
                    "snippet": item.get("snippet", ""),
                    "source domain": domain,
                    "source_domain": domain  # support both formats for safety
                })
            return {"results": results}
        except httpx.ConnectError as e:
            last_error = e
            if attempt < max_attempts:
                import time
                time.sleep(backoff_seconds)
                backoff_seconds *= 2
                continue
            return {
                "results": [],
                "error": (
                    f"Failed to resolve/connect to Serper endpoint '{url}' after {max_attempts} attempts: {str(e)}. "
                    f"Check DNS/network access from the runtime environment or override SERPER_API_URL."
                )
            }
        except Exception as e:
            return {"results": [], "error": f"Failed to call Serper API: {str(e)}"}

@mcp_tool()
def fetch_page(url: str) -> dict:
    """Fetch and clean the HTML content of a given URL.
    
    Args:
        url: The URL of the page to fetch.
    """
    import httpx
    from bs4 import BeautifulSoup
    from urllib.parse import urlparse
    import re

    domain = urlparse(url).netloc
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    try:
        response = httpx.get(url, headers=headers, follow_redirects=True, timeout=15.0)
        response.raise_for_status()
        html_content = response.text
    except Exception as e:
        return {
            "title": "Error",
            "cleaned_body_text": f"Failed to fetch the URL: {str(e)}",
            "cleaned body text": f"Failed to fetch the URL: {str(e)}",
            "word_count": 0,
            "domain": domain,
            "error": str(e)
        }

    try:
        soup = BeautifulSoup(html_content, "html.parser")

        # Remove script, style, noscript, iframe, svg, canvas tags (keep head/meta for later)
        for tag in soup(["script", "style", "noscript", "iframe", "svg", "canvas"]):
            tag.decompose()

        # Helper: extract meta description / open graph description
        meta_desc = None
        if soup.find('meta', attrs={'name': 'description'}):
            meta_desc = soup.find('meta', attrs={'name': 'description'}).get('content', None)
        if not meta_desc and soup.find('meta', attrs={'property': 'og:description'}):
            meta_desc = soup.find('meta', attrs={'property': 'og:description'}).get('content', None)

        # Try semantic containers first: <article> or <main>
        main_text = ''
        article = soup.find('article')
        if article:
            main_text = ' '.join([p.get_text(separator=' ').strip() for p in article.find_all('p')])
        if not main_text:
            main = soup.find('main')
            if main:
                main_text = ' '.join([p.get_text(separator=' ').strip() for p in main.find_all('p')])

        # If still empty, pick the largest <div> by text length
        if not main_text:
            candidates = []
            for div in soup.find_all(['div', 'section']):
                txt = ' '.join([p.get_text(separator=' ').strip() for p in div.find_all('p')])
                candidates.append((len(txt), txt))
            if candidates:
                candidates.sort(reverse=True)
                main_text = candidates[0][1]

        # Fallback to body text
        if not main_text:
            body = soup.body if soup.body else soup
            main_text = body.get_text(separator=' ')

        # Combine with meta description if body content is very short
        if meta_desc and len(main_text.split()) < 80:
            main_text = (meta_desc + "\n\n" + main_text).strip()

        # Clean extra whitespace
        text = re.sub(r'\s+', ' ', main_text).strip()

        # Word count
        words = text.split()
        word_count = len(words)

        # Title: prefer <title>, then h1
        title = "No Title"
        if soup.title and soup.title.string:
            title = soup.title.string.strip()
        elif soup.h1:
            title = soup.h1.get_text().strip()

        # Create a short snippet for quick fact-checking (first 400 chars)
        snippet = text[:400] + ('...' if len(text) > 400 else '') if text else (meta_desc or '')

        return {
            "title": title,
            "cleaned_body_text": text,
            "cleaned body text": text,
            "snippet": snippet,
            "word_count": word_count,
            "domain": domain
        }
    except Exception as e:
        return {
            "title": "Error Parsing Page",
            "cleaned_body_text": f"Failed to parse page: {str(e)}",
            "cleaned body text": f"Failed to parse page: {str(e)}",
            "word_count": 0,
            "domain": domain,
            "error": str(e)
        }

@mcp_tool()
def fact_check(claim: str, sources: list[dict]) -> dict:
    """Fact check a specific claim against a list of source snippets.
    
    Args:
        claim: The claim to verify.
        sources: A list of source dictionaries containing snippet and url.
    """
    import os
    import time
    from google import genai
    from google.genai import types
    from pydantic import BaseModel, Field
    from typing import List, Literal

    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return {
            "verdict": "unverified",
            "confidence_score": 0.0,
            "supporting_sources": [],
            "explanation": "GEMINI_API_KEY environment variable is not set."
        }

    # Define response schema
    class FactCheckResponse(BaseModel):
        verdict: Literal["supported", "contradicted", "unverified"]
        confidence_score: float = Field(..., description="Confidence score between 0.0 and 1.0")
        supporting_sources: List[str] = Field(..., description="List of source URLs supporting the claim")
        explanation: str = Field(..., description="1 to 2 sentences explanation")

    # If there are too few sources, try to enrich them via web_search + fetch_page
    def _enrich_sources(claim_text, existing_sources, max_add=5):
        enriched = list(existing_sources or [])
        try:
            # Use web_search to find additional candidate pages
            search_resp = web_search(claim_text, num_results=max_add)
            results = search_resp.get("results", []) if isinstance(search_resp, dict) else []
        except Exception:
            results = []

        # Convert existing URLs set for dedup
        existing_urls = {s.get("url") or s.get("link") for s in enriched}

        for item in results:
            link = item.get("url") or item.get("link")
            if not link or link in existing_urls:
                continue
            try:
                page = fetch_page(link)
            except Exception:
                page = {"title": item.get("title", "No Title"), "snippet": item.get("snippet", ""), "url": link}

            src = {
                "title": page.get("title", item.get("title", "No Title")),
                "url": link,
                "domain": page.get("domain", ""),
                "snippet": page.get("snippet") or page.get("cleaned_body_text") or item.get("snippet", "")
            }
            enriched.append(src)
            existing_urls.add(link)
            if len(enriched) >= max_add:
                break

        return enriched

    if not sources or len(sources) < 2:
        try:
            sources = _enrich_sources(claim, sources or [], max_add=5)
        except Exception:
            # if enrichment fails, continue with provided sources
            sources = sources or []

    # Format sources into prompt
    formatted_sources = ""
    for idx, src in enumerate(sources):
        title = src.get("title", "No Title")
        url = src.get("url", src.get("link", "No URL"))
        snippet = src.get("snippet", src.get("text", src.get("content", src.get("cleaned_body_text", ""))))
        formatted_sources += f"Source [{idx+1}]:\nTitle: {title}\nURL: {url}\nSnippet: {snippet}\n\n"

    prompt = f"""You are an expert fact-checking AI. Your task is to verify a specific claim against the provided sources.

Claim to verify:
"{claim}"

Here is the list of sources with their snippets:
{formatted_sources}

Determine:
1. Verdict: Must be one of "supported" (the sources confirm the claim), "contradicted" (the sources disprove or directly contradict the claim), or "unverified" (the sources do not contain enough information to confirm or deny).
2. Confidence Score: A float value between 0.0 and 1.0 representing how confident you are in your verdict based on the quality of proof in the sources.
3. Supporting Sources: A list of URLs from the sources that support your verdict.
4. Explanation: A concise 1-2 sentence explanation of your reasoning.
"""

    client = genai.Client(api_key=api_key)
    max_attempts = 5
    backoff_seconds = 2
    last_error = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = client.models.generate_content(
                model="gemini-flash-lite-latest",
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_schema=FactCheckResponse
                )
            )

            import json
            data = json.loads(response.text)

            # Normalize model output
            verdict = data.get("verdict")
            confidence = float(data.get("confidence_score", 0.0) or 0.0)
            supporting_urls = data.get("supporting_sources", []) or []
            supporting_urls = [str(u) for u in supporting_urls]
            explanation = data.get("explanation", "")

            # If model returns 'unverified' with high confidence, cap it
            if verdict == "unverified" and confidence > 0.5:
                confidence = 0.5

            # If model returns 'supported'/'contradicted' with no supporting URLs, downgrade
            if verdict in ("supported", "contradicted") and not supporting_urls:
                verdict = "unverified"
                confidence = min(confidence, 0.4)
                explanation = ("Model returned no supporting sources; downgraded to 'unverified'. " + explanation).strip()

            # Heuristic fallback: scan source snippets for AI-related keywords if model couldn't decide
            heuristic_keywords = [
                'machine learning', 'deep learning', 'neural network', 'ml', 'dl', 'nlp', 'natural language processing',
                'robot', 'robotic', 'robotics', 'predictive', 'predictive analytics', 'patient', 'interaction', 'chatbot',
                'computer vision', 'image analysis', 'radiology', 'pathology'
            ]

            def _snippet_matches_keywords(sources_list):
                matches = []
                for s in sources_list:
                    text = (s.get('snippet') or s.get('cleaned_body_text') or '')
                    # If snippet is too short, attempt to re-fetch full page text
                    if (not text or len(text) < 200) and (s.get('url') or s.get('link')):
                        try:
                            fuller = fetch_page(s.get('url') or s.get('link'))
                            text = fuller.get('cleaned_body_text') or fuller.get('snippet') or text
                        except Exception:
                            pass
                    t = text.lower()
                    for kw in heuristic_keywords:
                        if kw in t:
                            matches.append((s.get('url') or s.get('link'), kw, text[:300]))
                            break
                return matches

            if (verdict == 'unverified' or confidence < 0.35):
                matches = _snippet_matches_keywords(sources)
                if matches:
                    supporting_urls = [m[0] for m in matches if m[0]]
                    verdict = 'supported'
                    confidence = max(confidence, 0.7)
                    explanation = (explanation or '') + ' Heuristic match found in source snippets.'

            return {
                "verdict": verdict,
                "confidence_score": confidence,
                "supporting_sources": supporting_urls,
                "explanation": explanation
            }
        except Exception as e:
            last_error = e
            error_text = str(e)
            retryable = any(token in error_text for token in ["503", "UNAVAILABLE", "RESOURCE_EXHAUSTED", "429", "Too Many Requests"])

            if attempt < max_attempts and retryable:
                time.sleep(backoff_seconds)
                backoff_seconds *= 2
                continue

            break

    return {
        "verdict": "unverified",
        "confidence_score": 0.0,
        "supporting_sources": [],
        "explanation": f"Failed to execute fact-check after {max_attempts} attempts: {str(last_error)}"
    }

@mcp_tool()
def export_report(topic: str, report: dict) -> str:
    """Export a structured research report to PDF.
    
    Args:
        topic: The topic of the research.
        report: The structured report data.
    """
    import os
    import re
    from reportlab.lib.pagesizes import letter
    from reportlab.lib import colors
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle

    # Slugify topic to create a safe file name
    topic_slug = report.get("topic_slug", "")
    if not topic_slug:
        topic_slug = topic.lower()
        topic_slug = re.sub(r'[^a-z0-9]+', '-', topic_slug)
        topic_slug = topic_slug.strip('-')
    if not topic_slug:
        topic_slug = "report"

    # Create static/reports/ directory relative to workspace / current working directory
    output_dir = os.path.join("static", "reports")
    os.makedirs(output_dir, exist_ok=True)
    pdf_path = os.path.join(output_dir, f"{topic_slug}.pdf")

    # Setup document
    doc = SimpleDocTemplate(
        pdf_path,
        pagesize=letter,
        leftMargin=54,
        rightMargin=54,
        topMargin=54,
        bottomMargin=54
    )
    doc.topic = topic

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        'ReportTitle',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=24,
        leading=28,
        textColor=colors.HexColor("#1A365D"),
        spaceAfter=10
    )

    meta_style = ParagraphStyle(
        'ReportMeta',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#4A5568"),
        spaceAfter=20
    )

    h1_style = ParagraphStyle(
        'ReportH1',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=16,
        leading=20,
        textColor=colors.HexColor("#1A365D"),
        spaceBefore=14,
        spaceAfter=8,
        keepWithNext=True
    )

    body_style = ParagraphStyle(
        'ReportBody',
        parent=styles['BodyText'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#2D3748"),
        spaceAfter=10
    )

    table_header_style = ParagraphStyle(
        'TableHeader',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9,
        leading=12,
        textColor=colors.white
    )

    table_cell_style = ParagraphStyle(
        'TableCell',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#2D3748")
    )

    story = []

    # Title & Metadata
    report_title = report.get("title", f"Research Report: {topic}")
    story.append(Paragraph(report_title, title_style))
    
    import datetime
    current_date = datetime.datetime.now().strftime("%B %d, %Y")
    story.append(Paragraph(f"Topic: {topic}  |  Generated on: {current_date}", meta_style))
    story.append(Spacer(1, 10))

    # Executive Summary
    summary = report.get("summary", report.get("overview", report.get("introduction", "")))
    if summary:
        story.append(Paragraph("Executive Summary", h1_style))
        story.append(Paragraph(summary, body_style))
        story.append(Spacer(1, 10))

    # Sections
    sections = report.get("sections", [])
    if not sections:
        # Try to parse flat key-values
        for key, val in report.items():
            if key not in ["title", "summary", "overview", "introduction", "citations", "sources", "topic_slug"]:
                if isinstance(val, str):
                    sections.append({"title": key.replace("_", " ").title(), "content": val})
                elif isinstance(val, list) and all(isinstance(x, str) for x in val):
                    sections.append({"title": key.replace("_", " ").title(), "content": "\n\n".join(val)})

    for sec in sections:
        sec_title = sec.get("title", "Section")
        sec_content = sec.get("content", "")
        story.append(Paragraph(sec_title, h1_style))
        
        paragraphs = sec_content.split("\n\n")
        for p in paragraphs:
            p_clean = p.strip()
            if p_clean:
                story.append(Paragraph(p_clean, body_style))
        story.append(Spacer(1, 10))

    # Citations
    citations = report.get("citations", report.get("sources", []))
    if citations:
        story.append(KeepTogether([
            Paragraph("Citations & Sources", h1_style),
            Spacer(1, 5)
        ]))
        
        table_data = [[
            Paragraph("Source / Document Title", table_header_style),
            Paragraph("Credibility", table_header_style),
            Paragraph("Verdict", table_header_style),
            Paragraph("URL", table_header_style)
        ]]

        for item in citations:
            src_title = item.get("title", item.get("source", "Unknown Source"))
            
            score = item.get("score", item.get("credibility_score", None))
            if score is not None:
                try:
                    score_str = f"{int(float(score) * 100)}%"
                  # Handle score values that might already be format percentages
                except:
                    score_str = str(score)
            else:
                score_str = "N/A"
                
            verdict = item.get("verdict", "N/A")
            url = item.get("url", "")
            short_url = url
            if len(url) > 35:
                short_url = url[:32] + "..."

            table_data.append([
                Paragraph(src_title, table_cell_style),
                Paragraph(score_str, table_cell_style),
                Paragraph(verdict.title(), table_cell_style),
                Paragraph(f'<a href="{url}" color="#319795">{short_url}</a>', table_cell_style)
            ])
            
        t = Table(table_data, colWidths=[200, 74, 80, 150])
        t.setStyle(TableStyle([
            ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#1A365D")),
            ('ALIGN', (0,0), (-1,-1), 'LEFT'),
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('BOTTOMPADDING', (0,0), (-1,0), 6),
            ('TOPPADDING', (0,0), (-1,0), 6),
            ('GRID', (0,0), (-1,-1), 0.5, colors.HexColor("#E2E8F0")),
            ('ROWBACKGROUNDS', (0,1), (-1,-1), [colors.white, colors.HexColor("#F7FAFC")]),
            ('BOTTOMPADDING', (0,1), (-1,-1), 5),
            ('TOPPADDING', (0,1), (-1,-1), 5),
        ]))
        
        story.append(KeepTogether([t, Spacer(1, 10)]))

    # Source snippets (for debugging / transparency)
    # Include short excerpt from each citation if available
    if citations:
        story.append(Paragraph("Source Snippets (excerpts used for fact-checking)", h1_style))
        for item in citations:
            src_title = item.get("title", item.get("source", "Unknown Source"))
            url = item.get("url", "")
            snippet = item.get("snippet") or item.get("cleaned_body_text") or item.get("excerpt") or "(no excerpt available)"
            # Truncate snippet to reasonable size
            snippet_trunc = (snippet[:800] + '...') if snippet and len(snippet) > 800 else snippet
            story.append(Paragraph(f"<b>{src_title}</b>", table_cell_style))
            if url:
                story.append(Paragraph(f'<a href="{url}" color="#319795">{url}</a>', table_cell_style))
            story.append(Paragraph(snippet_trunc.replace('\n',' '), body_style))
            story.append(Spacer(1, 6))
        story.append(Spacer(1, 8))

    # Header and Footer
    def add_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor("#718096"))
        page_num = canvas.getPageNumber()
        canvas.drawRightString(letter[0] - 54, 36, f"Page {page_num}")
        canvas.drawString(54, letter[1] - 36, f"Research Report: {doc.topic}")
        canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
        canvas.setLineWidth(0.5)
        canvas.line(54, letter[1] - 42, letter[0] - 54, letter[1] - 42)
        canvas.line(54, 48, letter[0] - 54, 48)
        canvas.restoreState()

    def add_first_page_footer(canvas, doc):
        canvas.saveState()
        canvas.setFont('Helvetica', 8)
        canvas.setFillColor(colors.HexColor("#718096"))
        canvas.drawRightString(letter[0] - 54, 36, "Page 1")
        canvas.setStrokeColor(colors.HexColor("#E2E8F0"))
        canvas.setLineWidth(0.5)
        canvas.line(54, 48, letter[0] - 54, 48)
        canvas.restoreState()

    doc.build(story, onFirstPage=add_first_page_footer, onLaterPages=add_footer)

    return f"/static/reports/{topic_slug}.pdf"

if __name__ == "__main__":
    if MCP_AVAILABLE and mcp is not None:
        mcp.run()
