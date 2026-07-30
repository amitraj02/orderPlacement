import sys
import os
import time
import sqlite3
from datetime import datetime, date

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


def _load_credentials():
    """Load Dhan credentials from env or credential file."""
    client_id = os.environ.get("DHAN_CLIENT_ID")
    access_token = os.environ.get("DHAN_ACCESS_TOKEN")
    cred_file = os.path.join(current_dir, "livefeed", "mycredintial.txt")
    if (not client_id or not access_token) and os.path.exists(cred_file):
        with open(cred_file, "r") as f:
            for line in f:
                if line.startswith("DHAN_CLIENT_ID="):
                    client_id = line.split("=", 1)[1].strip().strip('"\'')
                elif line.startswith("DHAN_ACCESS_TOKEN="):
                    access_token = line.split("=", 1)[1].strip().strip('"\'')
    return client_id, access_token


def _setup_db(conn):
    """Create the option_chain table with a unique constraint to enable UPSERT."""
    conn.execute("""
        CREATE TABLE IF NOT EXISTS option_chain (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            candle_time     TEXT NOT NULL,
            expiry_date     TEXT,
            strike          INTEGER,
            instrument_type TEXT,
            security_id     TEXT,
            open            REAL,
            high            REAL,
            low             REAL,
            close           REAL,
            volume          INTEGER,
            oi              INTEGER,
            ltp             REAL,
            delta           REAL,
            gamma           REAL,
            UNIQUE(candle_time, security_id)   -- prevents duplicate candles
        )
    """)
    conn.commit()


def _upsert_candles(conn, records):
    """Insert candle records; update OHLCV if the same candle already exists."""
    conn.executemany("""
        INSERT INTO option_chain
            (candle_time, expiry_date, strike, instrument_type, security_id,
             open, high, low, close, volume, oi, ltp, delta, gamma)
        VALUES
            (:candle_time, :expiry_date, :strike, :instrument_type, :security_id,
             :open, :high, :low, :close, :volume, :oi, :ltp, :delta, :gamma)
        ON CONFLICT(candle_time, security_id) DO UPDATE SET
            open   = excluded.open,
            high   = excluded.high,
            low    = excluded.low,
            close  = excluded.close,
            volume = excluded.volume,
            oi     = excluded.oi,
            ltp    = excluded.ltp,
            delta  = excluded.delta,
            gamma  = excluded.gamma
    """, records)
    conn.commit()


def _fetch_intraday_candles(dhan, security_id, exchange_segment, instrument_type,
                             today_str, last_n=5):
    """
    Fetch the last `last_n` 1-minute OHLC candles for a security using
    Dhan's intraday_minute_data endpoint.

    Returns a list of dicts: [{'time': str, 'open', 'high', 'low', 'close', 'volume'}, ...]
    ordered oldest → newest, or [] on failure.
    """
    resp = dhan.intraday_minute_data(
        security_id=str(security_id),
        exchange_segment=exchange_segment,
        instrument_type=instrument_type,
        from_date=today_str,
        to_date=today_str,
        interval=1,
        oi=True
    )

    if resp.get("status") != "success":
        return []

    data = resp.get("data", {})
    timestamps = data.get("start_Time", data.get("timestamp", []))
    opens      = data.get("open",   [])
    highs      = data.get("high",   [])
    lows       = data.get("low",    [])
    closes     = data.get("close",  [])
    volumes    = data.get("volume", [])
    ois        = data.get("oi",     [])

    if not timestamps:
        return []

    candles = []
    for i in range(len(timestamps)):
        ts = timestamps[i]
        # Normalise timestamp to string "YYYY-MM-DD HH:MM:SS"
        if isinstance(ts, (int, float)):
            ts = datetime.fromtimestamp(ts / 1000 if ts > 1e10 else ts).strftime("%Y-%m-%d %H:%M:%S")
        candles.append({
            "time":   str(ts),
            "open":   float(opens[i])   if i < len(opens)   else 0.0,
            "high":   float(highs[i])   if i < len(highs)   else 0.0,
            "low":    float(lows[i])    if i < len(lows)    else 0.0,
            "close":  float(closes[i])  if i < len(closes)  else 0.0,
            "volume": int(volumes[i])   if i < len(volumes) else 0,
            "oi":     int(ois[i])       if i < len(ois)     else 0,
        })

    return candles[-last_n:]   # return only the most recent N candles


def print_option_chain_data(quiet=False):
    """
    Main data-fetch function called every cycle by run.py.

    Workflow:
      1. Get Nifty LTP → calculate ATM strike and 5 surrounding strikes
      2. Resolve Security IDs for each strike (CE + PE) from master CSV
      3. Fetch real 1-minute OHLC candles via intraday_minute_data for each security
      4. Fetch current LTP / OI / Greeks via quote_data  (for display table only)
      5. UPSERT candles into SQLite DB
      6. Return result dict for run.py to display

    Returns:
        dict  on success: { 'rows_saved', 'strikes', 'atm_strike',
                            'expiry_date', 'ltp', 'records' }
        0     on early failure (no Nifty LTP)
    """
    client_id, access_token = _load_credentials()
    dhan = dhanhq(DhanContext(client_id, access_token))

    # ── Step 1: Nifty spot LTP ──────────────────────────────────────────────
    ltp = get_nifty_ltp()
    if ltp is None:
        print("Error: Could not retrieve Nifty 50 LTP.")
        return 0

    atm_strike, strikes = calculate_strikes(ltp)
    expiry_date, security_ids = get_security_ids(strikes)
    today_str = date.today().strftime("%Y-%m-%d")

    # ── Step 2: Build list of (strike, type, sec_id) ────────────────────────
    instruments = []
    sec_id_list = []
    for strike in strikes:
        ce_id = security_ids.get(strike, {}).get("CE")
        pe_id = security_ids.get(strike, {}).get("PE")
        if ce_id and ce_id != "NOT FOUND":
            instruments.append((strike, "CE", ce_id))
            sec_id_list.append(int(ce_id))
        if pe_id and pe_id != "NOT FOUND":
            instruments.append((strike, "PE", pe_id))
            sec_id_list.append(int(pe_id))

    # ── Step 3: Fetch current quote data for display (LTP / OI / Delta) ────
    time.sleep(1.5)  # rate-limit guard
    quote_resp = dhan.quote_data({"NSE_FNO": sec_id_list})
    quote_map = {}
    if quote_resp.get("status") == "success":
        quote_map = quote_resp.get("data", {}).get("data", {}).get("NSE_FNO", {})

    # ── Step 4: Fetch Greeks from option_chain endpoint ─────────────────────
    time.sleep(3.5)
    oc_resp = dhan.option_chain(
        under_security_id=13,
        under_exchange_segment="IDX_I",
        expiry=expiry_date
    )
    oc_data = {}
    if oc_resp.get("status") == "success":
        oc_data = oc_resp.get("data", {}).get("data", {}).get("oc", {})

    # ── Step 5: Fetch real 1-minute OHLC candles per security ───────────────
    db_records = []
    display_rows = {}  # for the terminal table

    for strike, inst_type, sec_id in instruments:
        # Rate-limit: small pause between each intraday call
        time.sleep(0.8)

        candles = _fetch_intraday_candles(
            dhan,
            security_id=sec_id,
            exchange_segment="NSE_FNO",
            instrument_type="OPTIDX",
            today_str=today_str,
            last_n=5
        )

        # Greeks from option_chain
        strike_key = f"{float(strike):.6f}"
        oc_strike  = oc_data.get(strike_key, {})
        greek_key  = "ce" if inst_type == "CE" else "pe"
        greeks     = oc_strike.get(greek_key, {}).get("greeks", {})
        delta      = greeks.get("delta", 0.0)
        gamma      = greeks.get("gamma", 0.0)

        # Current LTP / OI from quote_data
        q          = quote_map.get(str(sec_id), {})
        current_ltp = q.get("last_price", 0.0)
        current_oi  = q.get("oi", 0)

        # Build DB records from real OHLC candles
        for candle in candles:
            db_records.append({
                "candle_time":     candle["time"],
                "expiry_date":     expiry_date,
                "strike":          strike,
                "instrument_type": inst_type,
                "security_id":     sec_id,
                "open":            candle["open"],
                "high":            candle["high"],
                "low":             candle["low"],
                "close":           candle["close"],
                "volume":          candle["volume"],
                "oi":              candle["oi"],
                "ltp":             current_ltp,
                "delta":           delta,
                "gamma":           gamma,
            })

        # Store display info (latest candle close as LTP proxy if quote fails)
        display_rows[(strike, inst_type)] = {
            "ltp":   current_ltp or (candles[-1]["close"] if candles else 0.0),
            "oi":    current_oi,
            "delta": delta,
        }

    # ── Step 6: UPSERT into SQLite ──────────────────────────────────────────
    db_path = os.path.join(current_dir, "option_chain_data.db")
    conn    = sqlite3.connect(db_path)
    _setup_db(conn)
    _upsert_candles(conn, db_records)
    conn.close()

    # ── Step 7: Terminal display table ──────────────────────────────────────
    fetch_time = datetime.now().strftime("%H:%M:%S")
    if not quiet:
        print("\n" + "=" * 130)
        print(f"  OPTION CHAIN — Real 1-Min OHLC  |  Nifty LTP: {ltp:,.2f}  |  Expiry: {expiry_date}  |  {fetch_time}")
        print("=" * 130)
        print(f"  {'STRIKE':<9} {'CE LTP':>8} {'CE OI':>12} {'CE Δ':>7}  │  {'PE LTP':>8} {'PE OI':>12} {'PE Δ':>7}")
        print(f"  {'-'*9} {'-'*8} {'-'*12} {'-'*7}  │  {'-'*8} {'-'*12} {'-'*7}")
        for strike in strikes:
            ce = display_rows.get((strike, "CE"), {})
            pe = display_rows.get((strike, "PE"), {})
            atm_tag = " ◀ ATM" if strike == atm_strike else ""
            print(
                f"  {str(strike):<9} "
                f"{ce.get('ltp', 0):>8.2f} "
                f"{ce.get('oi', 0):>12,} "
                f"{ce.get('delta', 0):>7.3f}  │  "
                f"{pe.get('ltp', 0):>8.2f} "
                f"{pe.get('oi', 0):>12,} "
                f"{pe.get('delta', 0):>7.3f}"
                f"{atm_tag}"
            )
        print("=" * 130 + "\n")

    # Build records list for run.py's display table
    records_for_display = []
    for (strike, inst_type), info in display_rows.items():
        records_for_display.append({
            "strike":          strike,
            "instrument_type": inst_type,
            "ltp":             info["ltp"],
            "oi":              info["oi"],
            "delta":           info["delta"],
        })

    return {
        "rows_saved":  len(db_records),
        "strikes":     strikes,
        "atm_strike":  atm_strike,
        "expiry_date": expiry_date,
        "ltp":         ltp,
        "records":     records_for_display,
    }


# ── Standalone runner (used directly, not via run.py) ───────────────────────
def main():
    print("Starting live feed — fetching real 1-min OHLC candles every 60s...")
    while True:
        try:
            print_option_chain_data(quiet=False)
            for remaining in range(60, 0, -1):
                sys.stdout.write(f"\rWaiting {remaining:2d}s for next update... (Ctrl+C to stop)")
                sys.stdout.flush()
                time.sleep(1)
            sys.stdout.write("\rFetching new data...                                  \n")
        except KeyboardInterrupt:
            print("\n\nLive feed stopped.")
            break
        except Exception as e:
            print(f"\nError: {e}")
            time.sleep(10)


if __name__ == "__main__":
    main()
