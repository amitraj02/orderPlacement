import sys
import os

# Ensure the script can import our modules from the 'livefeed' directory
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(current_dir, "livefeed"))

# Use the local DhanHQ SDK
sys.path.insert(0, "/Users/amitraj/git_repo_project/dhanQ API/one/DhanHQ-py/src")
from dhanhq import dhanhq, DhanContext

# pyrefly: ignore [missing-import]
from niftyLTP import get_nifty_ltp
# pyrefly: ignore [missing-import]
from nifty_striks_calculater import calculate_strikes
# pyrefly: ignore [missing-import]
from securityID_of_today_symbols import get_security_ids

def main():
    # 1. Setup DhanHQ client
    client_id = os.environ.get("DHAN_CLIENT_ID")
    access_token = os.environ.get("DHAN_ACCESS_TOKEN")
    
    cred_file = os.path.join(current_dir, "livefeed", 'mycredintial.txt')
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
    
    # 2. Get Nifty LTP and calculate ATM strikes
    print("Fetching live Nifty 50 Spot Price...")
    ltp = get_nifty_ltp()
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        sys.exit(1)
        
    atm_strike, strikes = calculate_strikes(ltp)
    print(f"Current Nifty LTP: {ltp} | ATM Strike: {atm_strike}")
    
    # 3. Get the Security IDs for these strikes using our existing function
    print("Fetching Option Security IDs...")
    expiry_date, security_ids = get_security_ids(strikes)
    
    # Extract all the valid Security IDs into a list of integers
    sec_id_list = []
    for strike in strikes:
        ce_id = security_ids.get(strike, {}).get('CE')
        pe_id = security_ids.get(strike, {}).get('PE')
        if ce_id and ce_id != "NOT FOUND":
            sec_id_list.append(int(ce_id))
        if pe_id and pe_id != "NOT FOUND":
            sec_id_list.append(int(pe_id))
            
    if not sec_id_list:
        print("No valid Security IDs found to fetch LTP.")
        sys.exit(1)
        
    # 4. Fetch the LTP for all these option Security IDs at once via the REST API
    # The Dhan API aggressively rate-limits consecutive REST calls. Since we just called it 
    # for the Nifty 50 spot price a millisecond ago, we must sleep for 1 second to prevent a failure.
    print(f"Fetching live prices for {len(sec_id_list)} options using quote_data...")
    import time
    time.sleep(1)
    
    securities = {"NSE_FNO": sec_id_list}
    ticker_response = dhan.quote_data(securities)
    
    if ticker_response.get('status') != 'success':
        print(f"Failed to get quote data: {ticker_response}")
        sys.exit(1)
        
    # Parse the response data
    data = ticker_response.get('data', {})
    if 'data' in data:
        data = data['data']
        
    nse_fno_data = data.get('NSE_FNO', {})
    
    # 5. Print the results out beautifully
    print("\n" + "="*80)
    print(f" LIVE OPTION PRICES (Expiry: {expiry_date})")
    print("="*80)
    print(f" {'STRIKE':<10} | {'CALL (CE) SEC_ID':<18} | {'CE LTP':<10} | {'PUT (PE) SEC_ID':<18} | {'PE LTP':<10}")
    print("-" * 80)
    
    for strike in strikes:
        ce_id = str(security_ids.get(strike, {}).get('CE', 'N/A'))
        pe_id = str(security_ids.get(strike, {}).get('PE', 'N/A'))
        
        ce_ltp = nse_fno_data.get(ce_id, {}).get('last_price', 'N/A')
        pe_ltp = nse_fno_data.get(pe_id, {}).get('last_price', 'N/A')
        
        atm_marker = " <-- ATM" if strike == atm_strike else ""
        
        print(f" {str(strike):<10} | {ce_id:<18} | {str(ce_ltp):<10} | {pe_id:<18} | {str(pe_ltp):<10} {atm_marker}")
        
    print("="*80 + "\n")

if __name__ == "__main__":
    main()