import mcp_server

url='https://pmc.ncbi.nlm.nih.gov/articles/PMC11702416/'
print('Fetching', url)
page = mcp_server.fetch_page(url)
print('Page title:', page.get('title'))
print('Snippet preview:', (page.get('snippet') or page.get('cleaned_body_text',''))[:300])

report = {
    'title': 'AI in Healthcare (debug with snippets)',
    'summary': 'This report was regenerated to include source snippets for debugging fact-checks.',
    'key_claims': [
        'AI improves diagnostic accuracy',
        'AI enables personalized treatment planning',
        'AI automates administrative tasks'
    ],
    'fact_check_results': [],
    'citations': [
        {
            'title': page.get('title','PMC Article'),
            'url': url,
            'domain': page.get('domain'),
            'snippet': page.get('snippet') or page.get('cleaned_body_text')
        }
    ],
    'topic_slug': 'ai-in-healthcare'
}

out = mcp_server.export_report('AI in Healthcare', report)
print('Exported to', out)
