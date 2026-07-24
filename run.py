import sys
import os
import time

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
    print("Bot is running silently. Only [🔥 BUY SIGNAL] alerts will be printed...\n")
    
    # Run endlessly, updating every 60 seconds
    while True:
        try:
            # Task 1 & 2: Fetch and Store Option Chain Data
            print_option_chain_data(quiet=True)
            
            # Task 3: Analyze the recently stored data for trading signals
            run_algo(quiet=True)
            
            # Live countdown timer on the terminal (silent)
            for remaining in range(60, 0, -1):
                time.sleep(1)
            
        except KeyboardInterrupt:
            print("\n\nLive bot stopped by user.")
            break
        except Exception as e:
            print(f"\nError occurred: {e}")
            time.sleep(10)

if __name__ == "__main__":
    main()
