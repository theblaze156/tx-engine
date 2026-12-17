import json, urllib.request

endpoints = [
    ("Cloudflare", "https://cloudflare-eth.com"),
    ("Ankr ETH", "https://rpc.ankr.com/eth"),
    ("Ankr Base", "https://rpc.ankr.com/base"),
    ("PublicNode ETH", "https://ethereum-rpc.publicnode.com"),
    ("PublicNode Base", "https://base-rpc.publicnode.com"),
    ("LlamaNodes", "https://eth.llamarpc.com"),
    ("1RPC", "https://1rpc.io/eth"),
]

body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": "eth_blockNumber", "params": []})

for name, url in endpoints:
    try:
        req = urllib.request.Request(
            url, data=body.encode(),
            headers={"Content-Type": "application/json"}
        )
        resp = urllib.request.urlopen(req, timeout=10)
        data = json.loads(resp.read())
        block = int(data["result"], 16)
        print(f"  OK   {name:20s} block={block}")
    except Exception as e:
        print(f"  FAIL {name:20s} {e}")
