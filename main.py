from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import requests
import uvicorn
from datetime import datetime

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

def calculate_logic(df):
    df['EMA50'] = df['Close'].ewm(span=50, adjust=False).mean()
    df['EMA200'] = df['Close'].ewm(span=200, adjust=False).mean()
    
    delta = df['Close'].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / loss
    df['RSI'] = 100 - (100 / (1 + rs))
    
    df['Momentum'] = df['Close'].pct_change(periods=10) * 100

    current_price = float(df['Close'].iloc[-1])
    ema50 = float(df['EMA50'].iloc[-1])
    ema200 = float(df['EMA200'].iloc[-1])
    rsi = float(df['RSI'].iloc[-1])
    momentum = float(df['Momentum'].iloc[-1])

    signal = "WAIT"
    reason = "Indicators are conflicting. No clear trend."
    
    if current_price > ema50 and ema50 > ema200 and rsi < 70 and momentum > 0:
        signal = "CALL (BUY)"
        reason = "Strong Uptrend: Price > EMA50 > EMA200. RSI healthy."
    elif current_price < ema50 and ema50 < ema200 and rsi > 30 and momentum < 0:
        signal = "PUT (SELL)"
        reason = "Strong Downtrend: Price < EMA50 < EMA200. RSI weak."

    return {
        "price": round(current_price, 5),
        "ema50": round(ema50, 5),
        "ema200": round(ema200, 5),
        "rsi": round(rsi, 2),
        "momentum": round(momentum, 4),
        "signal": signal,
        "reason": reason,
        "time": datetime.utcnow().strftime("%H:%M:%S UTC")
    }

@app.get("/get_signal/{symbol}")
def get_signal(symbol: str, apikey: str = ""):
    if apikey == "":
        return {"error": "Please provide your TwelveData API Key."}

    try:
        api_symbol = symbol[:3] + "/" + symbol[3:] if len(symbol) == 6 else symbol
        url = f"https://api.twelvedata.com/time_series?symbol={api_symbol}&interval=15min&outputsize=250&apikey={apikey}"
        response = requests.get(url).json()
        
        if 'status' in response and response['status'] == 'error':
            return {"error": f"TwelveData Error: {response.get('message', 'Unknown error')}"}
            
        if 'values' not in response:
            return {"error": "Failed to fetch data from TwelveData."}

        df = pd.DataFrame(response['values'])
        df['Close'] = pd.to_numeric(df['close'])
        df = df.iloc[::-1].reset_index(drop=True)
        
        return calculate_logic(df)

    except Exception as e:
        return {"error": str(e)}

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
