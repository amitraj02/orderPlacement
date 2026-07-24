import sys
from niftyLTP import get_nifty_ltp

def calculate_strikes(ltp, step=50, num_strikes=5):
    """
    Calculate the ATM strike and surrounding strikes based on the LTP.
    For Nifty 50, the strike interval is 50.
    """
    # Round to nearest multiple of the step
    atm_strike = round(ltp / step) * step
    
    # Generate surrounding strikes centered around ATM
    half = num_strikes // 2
    strikes = [atm_strike + (i * step) for i in range(-half, half + 1)]
    
    return atm_strike, strikes

def get_symbols_for_strikes(strikes):
    """
    Finds the nearest expiry from the Dhan CSV and constructs the trading symbols
    in the requested format: Index + Expiry Date + Strike + CE/PE.
    """
    try:
        import pandas as pd
    except ImportError:
        print("Pandas is not installed. Returning constructed string symbols.")
        symbols = {}
        for s in strikes:
            symbols[s] = {"CE": f"NIFTY_EXPIRY_{s}_CE", "PE": f"NIFTY_EXPIRY_{s}_PE"}
        return "UNKNOWN", symbols

    csv_path = "/Users/amitraj/git_repo_project/LiveOrderPlacement/api-scrip-master-detailed.csv"
    try:
        df = pd.read_csv(csv_path, low_memory=False)
    except Exception as e:
        print(f"Failed to read CSV: {e}")
        return "UNKNOWN", {}
        
    # Filter for Nifty Options
    df_nifty = df[
        (df['EXCH_ID'] == 'NSE') & 
        (df['INSTRUMENT'] == 'OPTIDX') & 
        (df['UNDERLYING_SYMBOL'] == 'NIFTY')
    ].copy()
    
    # Find Nearest Expiry
    today = pd.Timestamp('today').normalize()
    df_nifty['DATE'] = pd.to_datetime(df_nifty['SM_EXPIRY_DATE'], format='%Y-%m-%d', errors='coerce')
    future_expiries = df_nifty[df_nifty['DATE'] >= today].sort_values('DATE')
    
    if future_expiries.empty:
        return "UNKNOWN", {}
        
    nearest_expiry = future_expiries.iloc[0]['SM_EXPIRY_DATE']
    
    # Format the date to standard NSE Option format (e.g. 21JUL26)
    formatted_date = pd.to_datetime(nearest_expiry).strftime('%d%b%y').upper()
    
    results = {}
    for strike in strikes:
        results[strike] = {
            'CE': f"NIFTY{formatted_date}{strike}CE",
            'PE': f"NIFTY{formatted_date}{strike}PE"
        }
        
    return nearest_expiry, results

def main():
    print("Calling niftyLTP.py to fetch live Nifty 50 Spot Price...")
    ltp = get_nifty_ltp()
    
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        sys.exit(1)
        
    atm_strike, strikes = calculate_strikes(ltp)
    
    print("\n" + "="*70)
    print(f" NIFTY 50 LTP       : {ltp}")
    print(f" CALCULATED ATM     : {atm_strike}")
    print("="*70)
    
    print("Fetching Trading Symbols from CSV for calculated strikes...")
    expiry_date, strike_symbols = get_symbols_for_strikes(strikes)
    print(f" Nearest Expiry Date: {expiry_date}")
    
    print("-" * 70)
    print(f" {'STRIKE':<10} | {'CALL OPTION (CE) SYMBOL':<25} | {'PUT OPTION (PE) SYMBOL'}")
    print("-" * 70)
    
    for strike in strikes:
        data = strike_symbols.get(strike, {})
        ce_sym = data.get('CE', f'NIFTY+EXP+{strike}+CE')
        pe_sym = data.get('PE', f'NIFTY+EXP+{strike}+PE')
        
        atm_marker = "<-- ATM" if strike == atm_strike else ""
        print(f" {str(strike):<10} | {ce_sym:<25} | {pe_sym:<25} {atm_marker}")
            
    print("="*70 + "\n")

if __name__ == "__main__":
    main()
