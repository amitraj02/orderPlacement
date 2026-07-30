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
        raise ValueError("Exactly 5 candles are required.")

    c1, c2, c3, c4, c5 = candles

    # C3 must be the unique lowest low (strictly less than all others)
    cond1 = (
        c3['low'] < c1['low'] and
        c3['low'] < c2['low'] and
        c3['low'] < c4['low'] and
        c3['low'] < c5['low']
    )

    # C4 Green
    cond2 = c4['close'] > c4['open']

    # C5 Green
    cond3 = c5['close'] > c5['open']

    # Break confirmation: C5 closes above C2 high
    cond4 = c5['close'] > c3['high']

    # Price structure
    cond5 = (
        c1['close'] > c2['close'] and
        c2['close'] > c3['low'] and
        c3['low'] < c4['open'] and
        c4['open'] < c5['open']
    )

    return cond1 and cond2 and cond3 and cond4 and cond5