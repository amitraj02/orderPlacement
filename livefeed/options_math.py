import math
from datetime import datetime
from scipy.stats import norm

# Risk-free interest rate (approximate for India)
RISK_FREE_RATE = 0.10

def _black_scholes_price(S, K, T, r, sigma, option_type):
    if T <= 0.0 or sigma <= 0.0:
        return 0.0
        
    d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    d2 = d1 - sigma * math.sqrt(T)
    
    if option_type == "CE":
        price = S * norm.cdf(d1) - K * math.exp(-r * T) * norm.cdf(d2)
    else:
        price = K * math.exp(-r * T) * norm.cdf(-d2) - S * norm.cdf(-d1)
    
    return price

def calculate_iv(S, K, T, r, market_price, option_type, max_iterations=100, tolerance=1e-5):
    """
    Approximates Implied Volatility (IV) using the Newton-Raphson method.
    """
    if T <= 0.0 or market_price <= 0.0:
        return 0.0001
        
    sigma = 0.30 # initial guess of 30%
    for i in range(max_iterations):
        price = _black_scholes_price(S, K, T, r, sigma, option_type)
        diff = market_price - price
        
        if abs(diff) < tolerance:
            break
            
        # Vega (derivative of price with respect to volatility)
        d1 = (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
        vega = S * norm.pdf(d1) * math.sqrt(T)
        
        if vega == 0.0:
            break
            
        sigma = sigma + diff / vega
        
        if sigma <= 0.0:
            sigma = 0.0001 # Prevent negative volatility
            
    return sigma

def calculate_greeks(S, K, expiry_date_str, market_price, option_type):
    """
    Calculates Delta and Gamma for a given option contract.
    Returns: (delta, gamma, iv)
    """
    if not expiry_date_str or market_price <= 0.0:
        return 0.0, 0.0, 0.0
        
    try:
        # The expiry dates in nifty_options_master.csv are in "YYYY-MM-DD" format
        expiry_date = datetime.strptime(expiry_date_str, "%Y-%m-%d")
        now = datetime.now()
        
        # Calculate Time to Expiration in Years
        delta_time = expiry_date - now
        T = delta_time.total_seconds() / (365.25 * 24 * 3600)
        
        if T <= 0.0:
            return 1.0 if option_type == "CE" else -1.0, 0.0, 0.0
            
    except Exception:
        # Fallback if date parsing fails
        return 0.0, 0.0, 0.0
        
    # Calculate IV first
    iv = calculate_iv(S, K, T, RISK_FREE_RATE, market_price, option_type)
    
    # Calculate Greeks
    d1 = (math.log(S / K) + (RISK_FREE_RATE + 0.5 * iv ** 2) * T) / (iv * math.sqrt(T))
    
    gamma = norm.pdf(d1) / (S * iv * math.sqrt(T))
    
    if option_type == "CE":
        delta = norm.cdf(d1)
    else:
        delta = norm.cdf(d1) - 1.0
        
    return delta, gamma, iv
