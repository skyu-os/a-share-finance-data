"""TDX MCP 客户端测试 — 初始化 + 拉取工具列表 + 测试行情调用"""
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
    }).encode()
    req = urllib.request.Request(URL, data=payload, headers=h, method='POST')
    resp = urllib.request.urlopen(req, context=ctx, timeout=15)
    body = resp.read().decode()
    sid = resp.headers.get('Mcp-Session-Id', '')
    # Parse SSE body
    lines = body.strip().split('\n')
    data_lines = [l[6:] for l in lines if l.startswith('data:')]
    result = json.loads(data_lines[0]) if data_lines else {}
    return result, sid

# Step 1: Initialize
print('=== Step 1: Initialize ===')
result, session_id = call_mcp('initialize', {
    'protocolVersion': '2024-11-05',
    'capabilities': {},
    'clientInfo': {'name': 'claude-code', 'version': '1.0'}
})
print(f'Server: {result.get("result", {}).get("serverInfo", {})}')
print(f'Session: {session_id}')

# Step 2: List tools
print('\n=== Step 2: tools/list ===')
result2, _ = call_mcp('tools/list', session_id=session_id)
tools = result2.get('result', {}).get('tools', [])
for t in tools:
    print(f'  {t["name"]}: {t.get("description", "")[:80]}')
print(f'Total: {len(tools)} tools')

# Step 3: Test a simple call — get stock list or quote
print('\n=== Step 3: Test call ===')
stock_tools = [t for t in tools if any(kw in t['description'].lower() for kw in ['股票', '行情', '报价', 'stock', 'quote', 'price'])]
if stock_tools:
    test_tool = stock_tools[0]['name']
    print(f'Testing: {test_tool}')
    try:
        # Try with a common stock code
        result3, _ = call_mcp('tools/call', {
            'name': test_tool,
            'arguments': {'code': '600519', 'market': 'SH'}
        }, session_id=session_id)
        content = result3.get('result', {}).get('content', [])
        for c in content[:3]:
            print(f'  {c.get("text", "")[:300]}')
    except Exception as e:
        print(f'  Failed: {e}')
else:
    # Just list all available tools for inspection
    print('No obvious stock tools found. All tools:')
    for t in tools:
        params = t.get('inputSchema', {}).get('properties', {})
        param_str = ', '.join(params.keys()) if params else 'no params'
        print(f'  {t["name"]}({param_str}): {t.get("description","")[:100]}')
