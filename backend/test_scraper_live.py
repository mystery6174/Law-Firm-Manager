import urllib.request
import urllib.parse
import re
import json

def fetch_live_kanoon_judgments(query, max_results=10):
    if not query:
        query = "Supreme Court landmark judgment"
    url = f"https://indiankanoon.org/search/?formInput={urllib.parse.quote(query)}"
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    req = urllib.request.Request(url, headers=headers)
    try:
        html = urllib.request.urlopen(req, timeout=8).read().decode('utf-8')
    except Exception as e:
        print("Live search request failed:", e)
        return []

    results = []
    # Find all <article class="result"> blocks
    articles = re.findall(r'<article class="result".*?</article>', html, re.DOTALL)
    for index, art in enumerate(articles, 1):
        # Extract title and link
        title_match = re.search(r'<h4 class="result_title">\s*<a href="([^"]+)">(.*?)</a>', art, re.DOTALL)
        headline_match = re.search(r'<div class="headline">(.*?)</div>', art, re.DOTALL)
        
        if title_match:
            fragment_url = title_match.group(1)
            raw_title = title_match.group(2)
            clean_title = re.sub(r'<.*?>', '', raw_title).strip()
            clean_title = clean_title.replace('&nbsp;', ' ').replace('&quot;', '"').replace('&#39;', "'")
            
            # Extract doc_id from fragment_url or doc_url
            doc_id_match = re.search(r'/(\d+)/', fragment_url)
            doc_id = doc_id_match.group(1) if doc_id_match else str(index)
            full_doc_url = f"https://indiankanoon.org/doc/{doc_id}/"
            
            clean_headline = ""
            if headline_match:
                clean_headline = re.sub(r'<.*?>', '', headline_match.group(1)).strip()
                clean_headline = re.sub(r'\s+', ' ', clean_headline)
                clean_headline = clean_headline.replace('&nbsp;', ' ').replace('&quot;', '"').replace('&#39;', "'")
            
            # Infer court & year from title
            court = "Supreme Court of India" if ("Supreme Court" in clean_title or "vs The State" in clean_title) else "High Court / Tribunal"
            year = "Landmark Authority"
            year_match = re.search(r'\b(19\d\d|20\d\d)\b', clean_title)
            if year_match:
                year = year_match.group(1)
                
            results.append({
                'landmark_id': f"live_{doc_id}",
                'title': clean_title,
                'citation': f"IK Doc #{doc_id}",
                'court': court,
                'year': year,
                'category': 'Live Kanoon Search',
                'act_section': f"Query: {query}",
                'ratio_decidendi': clean_headline[:250] if clean_headline else clean_title,
                'summary': f"Live Authority from Indian Kanoon Judgments Database. Full Text Link: {full_doc_url}",
                'external_url': full_doc_url,
                'is_live': True
            })
            if len(results) >= max_results:
                break
                
    return results

if __name__ == '__main__':
    res = fetch_live_kanoon_judgments("Arnesh Kumar bail guidelines")
    print(f"Successfully fetched {len(res)} live results:")
    print(json.dumps(res[:3], indent=2))
