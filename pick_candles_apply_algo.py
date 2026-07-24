import sqlite3
import os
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

    for inst in instruments:
        strike = inst['strike']
        inst_type = inst['instrument_type']
        
        # Fetch the last 5 records (candles) for this strike and type
        cursor.execute('''
            SELECT timestamp, open, high, low, close
            FROM option_chain
            WHERE strike = ? AND instrument_type = ?
            ORDER BY timestamp DESC
            LIMIT 5
        ''', (strike, inst_type))
        
        rows = cursor.fetchall()
        
        # We need exactly 5 candles to apply our algo
        if len(rows) == 5:
            # The query returns DESC (latest first), but pattern needs chronological order (C1 to C5)
            rows.reverse()
            
            # Convert row objects to list of dictionaries format expected by algo_Script
            candles = []
            for row in rows:
                candles.append({
                    'open': row['open'],
                    'high': row['high'],
                    'low': row['low'],
                    'close': row['close']
                })
            
            # Apply the swing low algorithm
            if check_swing_low_pattern(candles):
                last_timestamp = rows[-1]['timestamp']
                print(f"[🔥 BUY SIGNAL] Swing Low Detected at {last_timestamp} for {strike} {inst_type}")
                pattern_found = True

    if not pattern_found and not quiet:
        print("No Swing Low patterns detected in the last 5 candles for any strike.")

    conn.close()

if __name__ == "__main__":
    main()