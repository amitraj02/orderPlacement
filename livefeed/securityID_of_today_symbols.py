import sys
import pandas as pd

# Reuse the logic to fetch live Nifty price and calculate ATM strikes
from niftyLTP import get_nifty_ltp
from nifty_striks_calculater import calculate_strikes

def get_security_ids(strikes):
    """
    Parses the Dhan master CSV to find the exact SECURITY_ID for the given strikes
    at the nearest expiry date.
    """
    csv_path = "/Users/amitraj/git_repo_project/LiveOrderPlacement/api-scrip-master-detailed.csv"
    try:
        df = pd.read_csv(csv_path, low_memory=False)
    except Exception as e:
        print(f"Failed to read CSV: {e}")
        return "UNKNOWN", {}
        
    # Filter for Nifty Options specifically
    df_nifty = df[
        (df['EXCH_ID'] == 'NSE') & 
        (df['INSTRUMENT'] == 'OPTIDX') & 
        (df['UNDERLYING_SYMBOL'] == 'NIFTY')
    ].copy()
    
    # Locate the Nearest Expiry Date mathematically
    today = pd.Timestamp('today').normalize()
    df_nifty['DATE'] = pd.to_datetime(df_nifty['SM_EXPIRY_DATE'], format='%Y-%m-%d', errors='coerce')
    future_expiries = df_nifty[df_nifty['DATE'] >= today].sort_values('DATE')
    
    if future_expiries.empty:
        return "UNKNOWN", {}
        
    nearest_expiry = future_expiries.iloc[0]['SM_EXPIRY_DATE']
    df_expiry = df_nifty[df_nifty['SM_EXPIRY_DATE'] == nearest_expiry]
    
    # Loop through our target strikes and extract their specific Security IDs
    results = {}
    for strike in strikes:
        df_strike = df_expiry[df_expiry['STRIKE_PRICE'] == strike]
        strike_data = {}
        
        # Grab the Call (CE) Security ID
        ce_row = df_strike[df_strike['OPTION_TYPE'] == 'CE']
        if not ce_row.empty:
            strike_data['CE'] = str(ce_row.iloc[0]['SECURITY_ID'])
        else:
            strike_data['CE'] = "NOT FOUND"
            
        # Grab the Put (PE) Security ID
        pe_row = df_strike[df_strike['OPTION_TYPE'] == 'PE']
        if not pe_row.empty:
            strike_data['PE'] = str(pe_row.iloc[0]['SECURITY_ID'])
        else:
            strike_data['PE'] = "NOT FOUND"
            
        results[strike] = strike_data
        
    return nearest_expiry, results


def main():
    print("Fetching live Nifty LTP...")
    ltp = get_nifty_ltp()
    
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        sys.exit(1)
        
    # Get the ATM strike and the 5 surrounding strikes
    atm_strike, strikes = calculate_strikes(ltp)
    print(f"Current Nifty LTP: {ltp} | ATM Strike: {atm_strike}")
    
    print("Scanning master CSV for Security IDs...")
    expiry_date, security_ids = get_security_ids(strikes)
    
    # Print a beautiful table of the extracted Security IDs
    print("\n" + "="*60)
    print(f" TODAY's SECURITY IDs (Expiry: {expiry_date})")
    print("="*60)
    
    print(f" {'STRIKE':<10} | {'CALL (CE) SEC_ID':<18} | {'PUT (PE) SEC_ID'}")
    print("-" * 60)
    
    for strike in strikes:
        ce_id = security_ids.get(strike, {}).get('CE', 'N/A')
        pe_id = security_ids.get(strike, {}).get('PE', 'N/A')
        
        atm_marker = " <-- ATM" if strike == atm_strike else ""
        
        print(f" {str(strike):<10} | {ce_id:<18} | {pe_id:<18} {atm_marker}")
        
    print("="*60 + "\n")


if __name__ == "__main__":
    main()