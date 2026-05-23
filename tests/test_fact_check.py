import mcp_server

url='https://pmc.ncbi.nlm.nih.gov/articles/PMC11702416/'
print('Fetching', url)
page = mcp_server.fetch_page(url)
print('Title:', page.get('title'))

claim = 'Key AI technologies being integrated into healthcare systems include robotics, machine learning (ML), deep learning (DL), and natural language processing (NLP).'
sources = [{ 'title': page.get('title'), 'url': url, 'snippet': page.get('snippet') or page.get('cleaned_body_text') }]

print('Running fact_check...')
res = mcp_server.fact_check(claim, sources)
print('Result:')
print(res)
