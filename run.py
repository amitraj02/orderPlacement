import sys
import os
import time
from datetime import datetime, time as datetime_time

# --- CONFIGURATION ---
# Set the time interval for fetching data and analyzing candles.
# Options: "1m" (1-minute candles) or "3m" (3-minute candles)
TIME_INTERVAL = "1m" 
# ---------------------

# Ensure we have the correct path for our local modules
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

# Import the data fetching and storing function
from fetch_holc_of_today_securityIDS import print_option_chain_data
# Import the algorithmic check function
from pick_candles_apply_algo import main as run_algo

def main():
    print("================================================================================")
    print(" Starting Live Bot (Silent Mode) ")
    print(" - Fetching Live Option Chain Data")
    print(" - Storing Data Locally (SQLite)")
    print(" - Analyzing for Trading Signals (Swing Low)")
    print("================================================================================\n")
    print("Bot is running silently. Only [🔥🔥🔥 BUY SIGNAL] alerts will be printed...")
    
    if TIME_INTERVAL == "3m":
        sleep_seconds = 180
    else:
        sleep_seconds = 60
        
    print(f"Bot will analyze {TIME_INTERVAL} candles (updates every {sleep_seconds} seconds).\n")
    
    # Run endlessly
    while True:
        try:
            # Check if market is closed (3:30 PM IST)
            current_time = datetime.now().time()
            if current_time >= datetime_time(15, 30):
                print("\n\nMarket is closed (15:30). Shutting down live bot.")
                break

            # Task 1 & 2: Fetch and Store Option Chain Data
            result = print_option_chain_data(quiet=True)
            
            # --- Display Live Strike Table ---
            if isinstance(result, dict):
                rows_saved   = result['rows_saved']
                strikes      = result['strikes']
                atm_strike   = result['atm_strike']
                expiry_date  = result['expiry_date']
                ltp          = result['ltp']
                records      = result['records']
                
                # Build a lookup: strike -> {CE: {...}, PE: {...}}
                lookup = {}
                for rec in records:
                    s = rec['strike']
                    if s not in lookup:
                        lookup[s] = {}
                    lookup[s][rec['instrument_type']] = rec
                
                fetch_time = datetime.now().strftime('%H:%M:%S')
                print(f"\n{'─'*80}")
                print(f"  📡 Live Feed  |  Nifty LTP: {ltp:,.2f}  |  Expiry: {expiry_date}  |  {fetch_time}")
                print(f"{'─'*80}")
                print(f"  {'STRIKE':<9} {'CE LTP':>8} {'CE OI':>10} {'CE Δ':>7}  │  {'PE LTP':>8} {'PE OI':>10} {'PE Δ':>7}  {'':5}")
                print(f"  {'─'*9} {'─'*8} {'─'*10} {'─'*7}  │  {'─'*8} {'─'*10} {'─'*7}")
                for s in strikes:
                    ce = lookup.get(s, {}).get('CE', {})
                    pe = lookup.get(s, {}).get('PE', {})
                    atm_tag = " ◀ ATM" if s == atm_strike else ""
                    print(
                        f"  {str(s):<9} "
                        f"{ce.get('ltp', 0):>8.2f} "
                        f"{ce.get('oi', 0):>10,} "
                        f"{ce.get('delta', 0):>7.3f}  │  "
                        f"{pe.get('ltp', 0):>8.2f} "
                        f"{pe.get('oi', 0):>10,} "
                        f"{pe.get('delta', 0):>7.3f}"
                        f"{atm_tag}"
                    )
                print(f"{'─'*80}")
                print(f"  ✅ Saved {rows_saved} rows to DB\n")
            else:
                rows_saved = result if result else 0  # fallback for error case (returns 0)

            # Task 3: Analyze the recently stored data for trading signals
            signals = run_algo(quiet=True)
            
            if signals:
                print("\n")
                for sig in signals:
                    print(sig)
                # Play an alert sound (works natively on macOS)
                os.system('say "Buy signal detected!" &')
            
            # Live countdown timer on the terminal (silent)
            for remaining in range(sleep_seconds, 0, -1):
                sys.stdout.write(f"\r[Live Feed] Next update in: {remaining:3d}s...  (Rows in DB: {rows_saved})  ")
                sys.stdout.flush()
                time.sleep(1)
                
            sys.stdout.write(f"\r[Live Feed] Fetching new data...                                                  ")
            sys.stdout.flush()
            
        except KeyboardInterrupt:
            print("\n\nLive bot stopped by user.")
            break
        except Exception as e:
            print(f"\nError occurred: {e}")
            time.sleep(10)

if __name__ == "__main__":
    main()
