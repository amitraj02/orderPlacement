import sqlite3
import os
import csv
from livefeed.algo_Script import check_swing_low_pattern

def main(quiet=False):
    db_path = os.path.join(os.path.dirname(__file__), 'option_chain_data.db')
    
    if not os.path.exists(db_path):
        print(f"Database not found at: {db_path}")
        return

    # Connect to the database
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row  # Enables column access by name
    cursor = conn.cursor()

    # Get distinct strike and instrument combinations
    cursor.execute("SELECT DISTINCT strike, instrument_type FROM option_chain")
    instruments = cursor.fetchall()

    if not quiet:
        print("Scanning option chain for Swing Low patterns...")
    pattern_found = False
    signals = []

    for inst in instruments:
        strike = inst['strike']
        inst_type = inst['instrument_type']
        
        # Fetch the last 5 real 1-minute OHLC candles for this strike and type
        cursor.execute('''
            SELECT candle_time, expiry_date, ltp, delta, open, high, low, close
            FROM option_chain
            WHERE strike = ? AND instrument_type = ?
            ORDER BY candle_time DESC
            LIMIT 5
        ''', (strike, inst_type))
        
        rows = cursor.fetchall()
        
        # We need exactly 5 candles to apply our algo
        if len(rows) == 5:
            # The query returns DESC (latest first), reverse to chronological (C1→C5)
            rows.reverse()

            # Use the real per-minute OHLC candles stored by intraday_minute_data
            candles = []
            for row in rows:
                candles.append({
                    'open':  row['open'],
                    'high':  row['high'],
                    'low':   row['low'],
                    'close': row['close'],
                })
            
            # Apply the swing low algorithm
            if check_swing_low_pattern(candles):
                latest_row = rows[-1]
                last_timestamp = latest_row['candle_time']
                
                # Write to CSV
                csv_path = os.path.join(os.path.dirname(__file__), 'signals.csv')
                file_exists = os.path.exists(csv_path)
                with open(csv_path, 'a', newline='') as csvfile:
                    fieldnames = ['date', 'time', 'index', 'strike', 'option_type', 'expiry', 'price', 'delta']
                    writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
                    if not file_exists:
                        writer.writeheader()
                    
                    date_part, time_part = last_timestamp.split(' ') if ' ' in last_timestamp else (last_timestamp, '')
                    writer.writerow({
                        'date': date_part,
                        'time': time_part,
                        'index': 'NIFTY',
                        'strike': strike,
                        'option_type': inst_type,
                        'expiry': latest_row['expiry_date'],
                        'price': latest_row['ltp'],
                        'delta': latest_row['delta']
                    })
                
                msg = f"[🔥 BUY SIGNAL] Swing Low Detected at {last_timestamp} for {strike} {inst_type}"
                if not quiet:
                    print(msg)
                signals.append(msg)
                pattern_found = True

    if not pattern_found and not quiet:
        print("No Swing Low patterns detected in the last 5 candles for any strike.")

    conn.close()
    
    return signals

if __name__ == "__main__":
    main()