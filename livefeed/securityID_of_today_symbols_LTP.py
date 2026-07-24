import os
import sys

# Import custom functions from our livefeed project
from niftyLTP import get_nifty_ltp
from nifty_striks_calculater import calculate_strikes
from securityID_of_today_symbols import get_security_ids

# Setup DhanHQ local SDK path
sys.path.insert(0, "/Users/amitraj/git_repo_project/dhanQ API/one/DhanHQ-py/src")
from dhanhq import dhanhq, DhanContext

def get_dhan_client():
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
    return dhanhq(dhan_context)

def main():
    print("Fetching live Nifty LTP...")
    ltp = get_nifty_ltp()
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        sys.exit(1)
        
    atm_strike, strikes = calculate_strikes(ltp)
    print(f"Current Nifty LTP: {ltp} | ATM Strike: {atm_strike}")
    
    print("Scanning master CSV for Security IDs...")
    expiry_date, security_ids = get_security_ids(strikes)
    
    # Collect all valid security IDs
    all_sec_ids = []
    
    for strike in strikes:
        ce_id = security_ids.get(strike, {}).get('CE')
        pe_id = security_ids.get(strike, {}).get('PE')
        
        if ce_id and ce_id != "N/A" and ce_id != "NOT FOUND":
            all_sec_ids.append(int(ce_id))
            
        if pe_id and pe_id != "N/A" and pe_id != "NOT FOUND":
            all_sec_ids.append(int(pe_id))
            
    if not all_sec_ids:
        print("Error: No valid security IDs found.")
        sys.exit(1)
        
    print(f"Fetching Live LTP for {len(all_sec_ids)} Options via Dhan API: {all_sec_ids}")
    import time
    time.sleep(1) # Prevent rate limit from earlier API calls
    dhan = get_dhan_client()
    
    # Fetch quote data for options (Segment: NSE_FNO)
    securities = {"NSE_FNO": all_sec_ids}
    response = dhan.quote_data(securities)
    
    if response.get('status') != 'success':
        print(f"Failed to fetch option quotes: {response}")
        sys.exit(1)
        
    data = response.get('data', {})
    if 'data' in data: # Handle nested 'data' key returned by some Dhan APIs
        data = data['data']
        
    fno_data = data.get('NSE_FNO', {})
    
    print("\n" + "="*70)
    print(f" TODAY's OPTION LTPs (Expiry: {expiry_date})")
    print("="*70)
    print(f" {'STRIKE':<10} | {'TYPE':<5} | {'SECURITY ID':<15} | {'LTP (₹)':<15}")
    print("-" * 70)
    
    for strike in strikes:
        ce_id = str(security_ids.get(strike, {}).get('CE', ''))
        pe_id = str(security_ids.get(strike, {}).get('PE', ''))
        
        atm_marker = " <-- ATM" if strike == atm_strike else ""
        
        # CE Data
        ce_ltp = "N/A"
        if ce_id in fno_data:
            ce_ltp = fno_data[ce_id].get('last_price', 'N/A')
        
        # PE Data
        pe_ltp = "N/A"
        if pe_id in fno_data:
            pe_ltp = fno_data[pe_id].get('last_price', 'N/A')
            
        print(f" {str(strike):<10} | {'CE':<5} | {ce_id:<15} | {ce_ltp:<15} {atm_marker}")
        print(f" {' ':<10} | {'PE':<5} | {pe_id:<15} | {pe_ltp:<15}")
        
        if strike != strikes[-1]:
            print("-" * 70)
            
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
