import sys
import csv
import os

# Import our custom function to fetch the live Nifty 50 Last Traded Price (LTP)
from niftyLTP import get_nifty_ltp

# Import our custom functions that calculate the At-The-Money (ATM) strike and construct the trading symbols
from nifty_striks_calculater import calculate_strikes, get_symbols_for_strikes

def main():
    print("Fetching live Nifty LTP...")
    
    # 1. Get the current live price of Nifty 50 from the Dhan API (using the logic in niftyLTP.py)
    ltp = get_nifty_ltp()
    
    # 2. Safety check: If the API failed to return a price, stop the script entirely
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        sys.exit(1)
        
    # 3. Use the live price (LTP) to mathematically round to the nearest At-The-Money (ATM) strike.
    # 'calculate_strikes' returns the ATM strike, and a list of 5 surrounding strikes 
    # (e.g., ATM-100, ATM-50, ATM, ATM+50, ATM+100)
    atm_strike, strikes = calculate_strikes(ltp)
    
    print(f"Current Nifty LTP: {ltp} | ATM Strike: {atm_strike}")
    
    print("Calculating symbols based on ATM...")
    
    # 4. Generate the exact trading symbols for our 5 strikes (e.g., NIFTY21JUL2624100CE)
    # This function looks up the nearest expiry date from the CSV and builds the formatted strings for us.
    expiry_date, strike_symbols = get_symbols_for_strikes(strikes)
    
    print("\n" + "="*50)
    print(f" TODAY's OPTION SYMBOLS (Expiry: {expiry_date})")
    print("="*50)
    
    # 5. Loop through each of our 5 calculated strikes
    for strike in strikes:
        
        # Extract the Call (CE) and Put (PE) symbols for this specific strike from our results dictionary
        ce_sym = strike_symbols[strike]['CE']
        pe_sym = strike_symbols[strike]['PE']
        
        # Create a small visual text marker so we can easily spot which strike is exactly at-the-money
        atm_marker = " (ATM)" if strike == atm_strike else ""
        
        # Print the final generated symbols directly to the terminal
        print(f"{ce_sym}{atm_marker}")
        print(f"{pe_sym}{atm_marker}")
        
    print("="*50 + "\n")
    
    # Call our new function to save these symbols to a CSV file
    save_symbols_csv(strikes, atm_strike, strike_symbols, expiry_date)

def save_symbols_csv(strikes, atm_strike, strike_symbols, expiry_date):
    """
    Saves the generated Option symbols into a CSV file so they can be easily loaded 
    by your trading bot for order placement.
    """
    # The file will be created in the same directory as this script
    script_dir = os.path.dirname(os.path.abspath(__file__))
    filename = os.path.join(script_dir, "symbols_today.csv")
    
    print(f"Saving symbols to {filename}...")
    
    with open(filename, mode='w', newline='') as file:
        writer = csv.writer(file)
        
        # Write the CSV headers
        writer.writerow(["Strike", "Option Type", "Symbol", "Is ATM", "Expiry"])
        
        # Loop through the strikes and write the rows
        for strike in strikes:
            is_atm = "Yes" if strike == atm_strike else "No"
            
            ce_sym = strike_symbols[strike]['CE']
            pe_sym = strike_symbols[strike]['PE']
            
            # Write a row for Call and a row for Put
            writer.writerow([strike, "CE", ce_sym, is_atm, expiry_date])
            writer.writerow([strike, "PE", pe_sym, is_atm, expiry_date])
            
    print(f"Successfully saved {len(strikes) * 2} symbols to symbols_today.csv.")

# This is the standard Python entry point. It ensures main() runs when you execute the file from the terminal.
if __name__ == "__main__":
    main()