def check_swing_low_pattern(candles: list) -> bool:
    """
    Checks if a given list of 5 candles forms a Swing Low Pattern.
    
            C1    C2    C3    C4    C5
                        |
                        |
                    Swing Low

    Conditions:
    1. C3 low is lowest among the 5 candles.
    2. C4 is Green (Close > Open).
    3. C5 is Green (Close > Open).
    4. C5 closes above C2 High (triggers BUY).
    
    Args:
        candles (list): A list of 5 dictionaries representing candles. 
                        Each dictionary must have keys: 'open', 'high', 'low', 'close' (can be case-insensitive if handled, but expects lowercase here).
                        Index 0 is C1, index 1 is C2, ..., index 4 is C5.
                        
    Returns:
        bool: True if the pattern is found, False otherwise.
    """
    if len(candles) != 5:
        raise ValueError("Exactly 5 candles are required to check the Swing Low pattern.")
        
    c1, c2, c3, c4, c5 = candles
    
    # Condition 1: C3 low is lowest among the 5 candles
    lowest_low = min(c['low'] for c in candles)
    cond1 = (c3['low'] == lowest_low)
    
    # Condition 2: C4 is Green (Close > Open)
    cond2 = (c4['close'] > c4['open'])
    
    # Condition 3: C5 is Green (Close > Open)
    cond3 = (c5['close'] > c5['open'])
    
    # Condition 4: C5 closes above C2 High
    cond4 = (c5['close'] > c2['high'])

    # Condition 5 : swing_low c1[close] > c2[close] and c2[close] > c3[low] and c3[low] < c4[open] and c4[open] < c5[open]  
    cond5 = (c1['close'] > c2['close']) and (c2['close'] > c3['low']) and (c3['low'] < c4['open']) and (c4['open'] < c5['close'])
    
    return cond1 and cond2 and cond3 and cond4 and cond5