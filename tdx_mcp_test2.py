"""TDX MCP 客户端 — 测试自然语言行情查询"""
import urllib.request, json, ssl

ctx = ssl.create_default_context()
URL = 'https://mcp.tdx.com.cn:3001/mcp'
HEADERS = {
    'Content-Type': 'application/json',
    'tdx-api-key': 'TDX-d9110e87ec261c43c9c65d768be4a01d',
    'Accept': 'application/json, text/event-stream'
}

def call_mcp(method, params=None, session_id=None):
    h = dict(HEADERS)
    if session_id:
        h['Mcp-Session-Id'] = session_id
    payload = json.dumps({
        'jsonrpc': '2.0',
        'method': method,
        'params': params or {},
        'id': 1
    }, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(URL, data=payload, headers=h, method='POST')
    resp = urllib.request.urlopen(req, context=ctx, timeout=30)
    body = resp.read().decode('utf-8')
    sid = resp.headers.get('Mcp-Session-Id', '')
    lines = body.strip().split('\n')
    data_lines = [l[6:] for l in lines if l.startswith('data:')]
    result = json.loads(data_lines[0]) if data_lines else {}
    return result, sid

# Initialize
result, sid = call_mcp('initialize', {
    'protocolVersion': '2024-11-05',
    'capabilities': {},
    'clientInfo': {'name': 'claude-code', 'version': '1.0'}
})
print(f'Session: {sid}')

# Test queries
queries = [
    "查询贵州茅台(600519)的最新行情，包括股价、涨跌幅、总市值、PE、PB",
    "查询平安银行(000001)、招商银行(600036)、工商银行(601398)三只银行股的最新估值对比，包括PE、PB、ROE",
    "查询最新一年白酒行业(申万)所有个股的PE中位数和市值分布",
]

for i, q in enumerate(queries):
    print(f'\n=== Query {i+1}: {q[:60]}... ===')
    result, _ = call_mcp('tools/call', {
        'name': 'tdx_wenda_quotes',
        'arguments': {'question': q}
    }, session_id=sid)

    content = result.get('result', {}).get('content', [])
    if not content:
        print(f'  Error: {result}')
        continue
    for c in content:
        text = c.get('text', '')
        # Print up to 1500 chars
        print(text[:1500])
        if len(text) > 1500:
            print('  ... (truncated)')
