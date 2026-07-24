import sys
import os
import time
import sqlite3
from datetime import datetime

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

def print_option_chain_data(quiet=False):
    # Setup authentication
    client_id = os.environ.get("DHAN_CLIENT_ID")
    access_token = os.environ.get("DHAN_ACCESS_TOKEN")
    
    cred_file = os.path.join(current_dir, "livefeed", 'mycredintial.txt')
    if (not client_id or not access_token) and os.path.exists(cred_file):
        with open(cred_file, 'r') as f:
            for line in f:
                if line.startswith("DHAN_CLIENT_ID="): client_id = line.split("=", 1)[1].strip().strip('"\'')
                elif line.startswith("DHAN_ACCESS_TOKEN="): access_token = line.split("=", 1)[1].strip().strip('"\'')
                    
    dhan = dhanhq(DhanContext(client_id, access_token))
    
    # 1. Fetch Nifty Spot to calculate ATM
    ltp = get_nifty_ltp()
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        return
        
    atm_strike, strikes = calculate_strikes(ltp)
    expiry_date, security_ids = get_security_ids(strikes)
    
    # 2. Prepare Security IDs
    sec_id_list = []
    for strike in strikes:
        ce = security_ids.get(strike, {}).get('CE')
        pe = security_ids.get(strike, {}).get('PE')
        if ce and ce != "NOT FOUND": sec_id_list.append(int(ce))
        if pe and pe != "NOT FOUND": sec_id_list.append(int(pe))
            
    # Sleep to prevent anti-spam rate limits from Dhan when making consecutive REST calls
    time.sleep(1.5)
    
    # 3. Fetch full Quote Data (for Live Price, OHLC, Volume, and OI)
    securities = {"NSE_FNO": sec_id_list}
    response = dhan.quote_data(securities)
    
    if response.get('status') != 'success':
        print(f"Failed to get quote data: {response}")
        return
        
    quote_data_res = response.get('data', {}).get('data', {}).get('NSE_FNO', {})
    
    # 4. Fetch the Option Chain Data to get the server Greeks
    time.sleep(3.5) # Wait past the 3-second strict rate limit for the option_chain endpoint
    oc_response = dhan.option_chain(under_security_id=13, under_exchange_segment="IDX_I", expiry=expiry_date)
    oc_data = oc_response.get('data', {}).get('data', {}).get('oc', {}) if oc_response.get('status') == 'success' else {}
    
    # 5. Print Table and parse data for DB
    current_time = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    if not quiet:
        print("\n" + "="*160)
        print(f" OPTION CHAIN DATA & SERVER GREEKS (Expiry: {expiry_date}) - {current_time}")
        print("="*160)
        
        # Header
        print(f" {'STRIKE':<8} | {'CE SEC_ID':<10} | {'CE LTP':<8} | {'CE OHLC (O/H/L/C)':<22} | {'CE VOL':<10} | {'CE OI':<10} | {'CE Δ':<7} | {'CE Γ':<7} || {'PE SEC_ID':<10} | {'PE LTP':<8} | {'PE OHLC (O/H/L/C)':<22} | {'PE VOL':<10} | {'PE OI':<10} | {'PE Δ':<7} | {'PE Γ':<7}")
        print("-" * 160)
    
    db_records = []
    
    for strike in strikes:
        ce_id = str(security_ids.get(strike, {}).get('CE', 'N/A'))
        pe_id = str(security_ids.get(strike, {}).get('PE', 'N/A'))
        
        c = quote_data_res.get(ce_id, {})
        p = quote_data_res.get(pe_id, {})
        
        # Get Greeks directly from the option chain endpoint payload
        strike_key = f"{float(strike):.6f}"
        oc_strike_data = oc_data.get(strike_key, {})
        ce_greeks = oc_strike_data.get('ce', {}).get('greeks', {})
        pe_greeks = oc_strike_data.get('pe', {}).get('greeks', {})
        
        ce_delta = ce_greeks.get('delta', 0.0)
        ce_gamma = ce_greeks.get('gamma', 0.0)
        pe_delta = pe_greeks.get('delta', 0.0)
        pe_gamma = pe_greeks.get('gamma', 0.0)
        
        # Append CE data for DB
        db_records.append({
            'timestamp': current_time,
            'expiry_date': expiry_date,
            'strike': strike,
            'instrument_type': 'CE',
            'security_id': ce_id,
            'ltp': c.get('last_price', 0.0),
            'open': c.get('ohlc', {}).get('open', 0.0),
            'high': c.get('ohlc', {}).get('high', 0.0),
            'low': c.get('ohlc', {}).get('low', 0.0),
            'close': c.get('ohlc', {}).get('close', 0.0),
            'volume': c.get('volume', 0),
            'oi': c.get('oi', 0),
            'delta': ce_delta,
            'gamma': ce_gamma
        })
        
        # Append PE data for DB
        db_records.append({
            'timestamp': current_time,
            'expiry_date': expiry_date,
            'strike': strike,
            'instrument_type': 'PE',
            'security_id': pe_id,
            'ltp': p.get('last_price', 0.0),
            'open': p.get('ohlc', {}).get('open', 0.0),
            'high': p.get('ohlc', {}).get('high', 0.0),
            'low': p.get('ohlc', {}).get('low', 0.0),
            'close': p.get('ohlc', {}).get('close', 0.0),
            'volume': p.get('volume', 0),
            'oi': p.get('oi', 0),
            'delta': pe_delta,
            'gamma': pe_gamma
        })
        
        # Format OHLC strings natively from the API response
        c_ohlc = f"{c.get('ohlc', {}).get('open', 0)}/{c.get('ohlc', {}).get('high', 0)}/{c.get('ohlc', {}).get('low', 0)}/{c.get('ohlc', {}).get('close', 0)}"
        p_ohlc = f"{p.get('ohlc', {}).get('open', 0)}/{p.get('ohlc', {}).get('high', 0)}/{p.get('ohlc', {}).get('low', 0)}/{p.get('ohlc', {}).get('close', 0)}"
        
        atm_marker = " <ATM>" if strike == atm_strike else ""
        
        # Print Row
        if not quiet:
            print(f" {str(strike):<8} | {ce_id:<10} | {c.get('last_price', 0):<8} | {c_ohlc:<22} | {c.get('volume', 0):<10} | {c.get('oi', 0):<10} | {ce_delta:<7.3f} | {ce_gamma:<7.4f} || {pe_id:<10} | {p.get('last_price', 0):<8} | {p_ohlc:<22} | {p.get('volume', 0):<10} | {p.get('oi', 0):<10} | {pe_delta:<7.3f} | {pe_gamma:<7.4f} {atm_marker}")
        
    if not quiet:
        print("="*160 + "\n")
    
    # Save the fetched data to DB
    save_option_chain_data_in_database(db_records)


def main():
    print("Starting 1-minute live feed for Option Chain Data (OHLC, Volume, OI) + Dhan Server Greeks...")
    
    # Run endlessly, updating every 60 seconds
    while True:
        try:
            print_option_chain_data()
            
            # Live countdown timer on the terminal
            for remaining in range(60, 0, -1):
                sys.stdout.write(f"\rWaiting {remaining:2d} seconds for next update... (Press Ctrl+C to stop)")
                sys.stdout.flush()
                time.sleep(1)
            sys.stdout.write("\rFetching new data...                                                  \n")
            
        except KeyboardInterrupt:
            print("\n\nLive feed stopped by user.")
            break
        except Exception as e:
            print(f"\nError occurred: {e}")
            time.sleep(10)

# save these holc in data base
def save_option_chain_data_in_database(records):
    # create db connection
    db_path = os.path.join(current_dir, "option_chain_data.db")
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    # Create table if it doesn't exist
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS option_chain (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp DATETIME,
            expiry_date TEXT,
            strike INTEGER,
            instrument_type TEXT,
            security_id TEXT,
            ltp REAL,
            open REAL,
            high REAL,
            low REAL,
            close REAL,
            volume INTEGER,
            oi INTEGER,
            delta REAL,
            gamma REAL
        )
    ''')
    
    # Insert records
    for row in records:
        cursor.execute('''
            INSERT INTO option_chain 
            (timestamp, expiry_date, strike, instrument_type, security_id, ltp, open, high, low, close, volume, oi, delta, gamma)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            row['timestamp'], row['expiry_date'], row['strike'], row['instrument_type'],
            row['security_id'], row['ltp'], row['open'], row['high'], row['low'],
            row['close'], row['volume'], row['oi'], row['delta'], row['gamma']
        ))
        
    conn.commit()
    conn.close()

if __name__ == "__main__":
    main()
