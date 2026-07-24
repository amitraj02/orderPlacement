import os
import sys

# Use the local DhanHQ SDK
sys.path.insert(0, "/Users/amitraj/git_repo_project/dhanQ API/one/DhanHQ-py/src")
from dhanhq import dhanhq, DhanContext

def main():
    # 1. Setup DhanHQ client
    client_id = os.environ.get("DHAN_CLIENT_ID")
    access_token = os.environ.get("DHAN_ACCESS_TOKEN")
    
    cred_file = os.path.join(os.path.dirname(__file__), 'mycredintial.txt')
    if (not client_id or not access_token) and os.path.exists(cred_file):
        with open(cred_file, 'r') as f:
            for line in f:
                if line.startswith("DHAN_CLIENT_ID="):
                    client_id = line.split("=", 1)[1].strip().strip('"\'')
                elif line.startswith("DHAN_ACCESS_TOKEN="):
                    access_token = line.split("=", 1)[1].strip().strip('"\'')
                    
    if not client_id or not access_token:
        print("Error: Missing DHAN_CLIENT_ID or DHAN_ACCESS_TOKEN")
        sys.exit(1)

    dhan_context = DhanContext(client_id, access_token)
    dhan = dhanhq(dhan_context)
    
    # 2. Get Nifty 50 OHLC Data
    print("Fetching Nifty 50 OHLC (Open, High, Low, Close)...")
    
    # Nifty 50 Index Security ID is 13 on segment IDX_I
    securities = {"IDX_I": [13]}
    
    # Use quote_data instead of ohlc_data to get full packet (which includes volume)
    response = dhan.quote_data(securities)
    
    if response.get('status') != 'success':
        print(f"Failed to get quote data: {response}")
        sys.exit(1)
        
    data = response.get('data', {})
    if 'data' in data:  # Handle nested 'data' key returned by the API
        data = data['data']
        
    idx_data = data.get('IDX_I', {})
    sec_data = idx_data.get('13', {})
    
    if not sec_data:
        print(f"Could not extract Nifty 50 data from response: {response}")
        sys.exit(1)
        
    ohlc = sec_data.get('ohlc', {})
    open_price = ohlc.get('open', 'N/A')
    high_price = ohlc.get('high', 'N/A')
    low_price = ohlc.get('low', 'N/A')
    close_price = ohlc.get('close', 'N/A')
    last_price = sec_data.get('last_price', 'N/A')
    volume = sec_data.get('volume', 'N/A')
    
    print("\n" + "="*50)
    print(" NIFTY 50 (LIVE DATA) ")
    print("="*50)
    print(f" Open   : {open_price}")
    print(f" High   : {high_price}")
    print(f" Low    : {low_price}")
    print(f" Close  : {close_price}")
    print("-" * 50)
    print(f" Volume : {volume}")
    print(f" LTP    : {last_price}")
    print("="*50 + "\n")

if __name__ == "__main__":
    main()
