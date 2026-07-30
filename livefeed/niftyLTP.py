import os
import sys

# Use the local DhanHQ SDK
sys.path.insert(0, "/Users/amitraj/git_repo_project/dhanQ API/one/DhanHQ-py/src")
from dhanhq import dhanhq, DhanContext

def get_nifty_ltp():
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
        return None

    dhan_context = DhanContext(client_id, access_token)
    dhan = dhanhq(dhan_context)
    
    # Nifty 50 Index Security ID is 13 on segment IDX_I
    securities = {"IDX_I": [13]}
    ticker_response = dhan.ticker_data(securities)
    
    if ticker_response.get('status') != 'success':
        print(f"Failed to get ticker data: {ticker_response}")
        return None
        
    data = ticker_response.get('data', {})
    if 'data' in data:
        data = data['data']
        
    idx_data = data.get('IDX_I', {})
    sec_data = idx_data.get('13', {})
    
    if not sec_data:
        print(f"Could not extract Nifty 50 data from response: {ticker_response}")
        return None
        
    last_price = sec_data.get('last_price')
    if last_price is not None:
        return float(last_price)
    return None

def main():
    print("Fetching Nifty 50 Last Traded Price (LTP)...")
    last_price = get_nifty_ltp()
    
    if last_price is None:
        print("Failed to retrieve a valid LTP.")
        sys.exit(1)
        
    print("\n" + "="*40)
    print(f" NIFTY 50 LTP : {last_price} ")
    print("="*40 + "\n")



if __name__ == "__main__":
    main()
