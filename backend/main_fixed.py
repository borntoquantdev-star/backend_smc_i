from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
import pandas as pd
import smartmoneyconcepts as smc
from chart_optimizer import generate_chart_image_fast, get_cache_info
import MetaTrader5 as mt5
from datetime import datetime, timedelta
import uvicorn
import os

app = FastAPI()

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ===== MetaTrader5 Configuration =====
MT5_SYMBOL = "XAUUSD"  # Gold/USD
MT5_LOGIN = None  # จะต้องกำหนด login, password, server ถ้าต้องการเชื่อมต่อ account เฉพาะ
MT5_PASSWORD = None
MT5_SERVER = None

def init_mt5():
    """เริ่มต้นการเชื่อมต่อ MetaTrader5"""
    try:
        if not mt5.initialize():
            print(f"❌ MT5 initialize() failed, error code: {mt5.last_error()}")
            return False
            
        # ถ้ามี login credentials ให้ login
        if MT5_LOGIN and MT5_PASSWORD and MT5_SERVER:
            if not mt5.login(MT5_LOGIN, password=MT5_PASSWORD, server=MT5_SERVER):
                print(f"❌ MT5 login failed, error code: {mt5.last_error()}")
                return False
                
        print("✅ MT5 connection initialized successfully")
        return True
    except Exception as e:
        print(f"❌ MT5 initialization error: {str(e)}")
        return False

def get_mt5_data(symbol: str, timeframe: str, count: int = 1000):
    """
    ดึงข้อมูลจาก MetaTrader5
    """
    if not init_mt5():
        return None
        
    # แปลง timeframe string เป็น MT5 timeframe
    timeframe_map = {
        "1m": mt5.TIMEFRAME_M1,
        "5m": mt5.TIMEFRAME_M5,
        "15m": mt5.TIMEFRAME_M15,
        "1h": mt5.TIMEFRAME_H1,
        "4h": mt5.TIMEFRAME_H4,
        "1d": mt5.TIMEFRAME_D1,
        "1w": mt5.TIMEFRAME_W1
    }
    
    if timeframe not in timeframe_map:
        print(f"❌ Unsupported timeframe: {timeframe}")
        return None
        
    mt5_timeframe = timeframe_map[timeframe]
    
    try:
        # ดึงข้อมูล
        rates = mt5.copy_rates_from_pos(symbol, mt5_timeframe, 0, count)
        
        if rates is None:
            print(f"❌ Failed to get rates for {symbol}, error: {mt5.last_error()}")
            return None
            
        if len(rates) == 0:
            print(f"❌ No data received for {symbol}")
            return None
            
        # แปลงเป็น DataFrame
        df = pd.DataFrame(rates)
        
        # แปลง timestamp เป็น datetime
        df['Date'] = pd.to_datetime(df['time'], unit='s')
        
        # เปลี่ยนชื่อ columns ให้ตรงกับระบบเดิม
        df = df.rename(columns={
            'open': 'Open',
            'high': 'High', 
            'low': 'Low',
            'close': 'Close',
            'tick_volume': 'volume'
        })
        
        # เลือกเฉพาะ columns ที่ต้องการ
        df = df[['Date', 'Open', 'High', 'Low', 'Close', 'volume']].copy()
        
        # ตั้ง Date เป็น index
        df = df.set_index('Date')
        
        print(f"✅ Retrieved {len(df)} {timeframe} bars for {symbol}")
        return df
        
    except Exception as e:
        print(f"❌ Error getting MT5 data: {str(e)}")
        return None
    finally:
        # ปิดการเชื่อมต่อ
        mt5.shutdown()

def get_data_source(frame: str = "1m", count: int = 1000):
    """
    ดึงข้อมูลจาก MT5 หรือ fallback ไปยัง CSV
    """
    # ลองดึงจาก MT5 ก่อน
    mt5_data = get_mt5_data(MT5_SYMBOL, frame, count)
    
    if mt5_data is not None and len(mt5_data) > 0:
        print(f"📈 Using MT5 data: {len(mt5_data)} bars")
        return mt5_data
    
    # ถ้า MT5 ไม่ได้ ใช้ CSV backup
    print("⚠️  MT5 data not available, falling back to CSV...")
    try:
        backup_data = pd.read_csv("output_fixed1.csv", parse_dates=["Date"], index_col="Date")
        print(f"📁 Using CSV backup: {len(backup_data)} bars")
        return backup_data
    except Exception as e:
        print(f"❌ CSV backup also failed: {str(e)}")
        raise HTTPException(status_code=500, detail="No data source available")

allowed_frames = ["1m", "5m", "15m", "1h", "4h", "1d", "1w"]

def resample_data(data, target_frame):
    """Resample data to target timeframe"""
    try:
        if target_frame == "1m":
            return data
        elif target_frame == "5m":
            return data.resample("5T").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "volume": "sum"
            }).dropna()
        elif target_frame == "15m":
            return data.resample("15T").agg({
                "Open": "first",
                "High": "max", 
                "Low": "min",
                "Close": "last",
                "volume": "sum"
            }).dropna()
        elif target_frame == "1h":
            return data.resample("1H").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "volume": "sum"
            }).dropna()
        elif target_frame == "4h":
            return data.resample("4H").agg({
                "Open": "first",
                "High": "max",
                "Low": "min", 
                "Close": "last",
                "volume": "sum"
            }).dropna()
        elif target_frame == "1d":
            return data.resample("1D").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last", 
                "volume": "sum"
            }).dropna()
        elif target_frame == "1w":
            return data.resample("1W").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "volume": "sum"
            }).dropna()
    except Exception as e:
        print(f"❌ Resample error: {str(e)}")
        return data

def convert_and_sanitize(data):
    """Convert numpy/pandas types to JSON serializable types"""
    if isinstance(data, dict):
        return {key: convert_and_sanitize(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [convert_and_sanitize(item) for item in data]
    elif hasattr(data, 'item'):  # numpy scalar
        return data.item()
    elif hasattr(data, 'isoformat'):  # datetime
        return data.isoformat()
    else:
        return data

@app.get("/images/{filename}")
async def get_image(filename: str):
    """Serve static image files"""
    file_path = f"images/{filename}"
    if os.path.exists(file_path):
        return FileResponse(file_path)
    else:
        raise HTTPException(status_code=404, detail="Image not found")

@app.get("/data")
def get_data(frame: str = Query("1m"), index: int = Query(0)):
    if frame not in allowed_frames:
        raise HTTPException(status_code=400, detail="Unsupported timeframe.")
    
    # ดึงข้อมูลจาก MT5 หรือ CSV backup
    source_data = get_data_source(frame, count=max(index + 100, 1000))
    
    if frame == "1m":
        df = source_data.iloc[:index+1]
    else:
        df = resample_data(source_data.iloc[:index+1], frame)
    df = df.reset_index()
    if frame in ["1d", "1w"]:
        df["time"] = df["Date"].dt.strftime("%Y-%m-%d")
    else:
        df["time"] = df["Date"].apply(lambda x: int(x.timestamp()))
    df = df.drop(columns=["Date"])
    return df.to_dict(orient="records")

@app.get("/timeframes")
def get_timeframes():
    return {"supported_timeframes": allowed_frames}

@app.get("/stats")
def get_stats():
    try:
        print("📊 Calling get_stats endpoint...")
        # ดึงข้อมูลจาก MT5 หรือ CSV backup
        source_data = get_data_source("1m", count=1000)
        print(f"✅ Got data: {len(source_data)} records")
        
        stats = {
            "open_min": float(source_data["Open"].min()),
            "open_max": float(source_data["Open"].max()),
            "high_max": float(source_data["High"].max()),
            "low_min": float(source_data["Low"].min()),
            "close_min": float(source_data["Close"].min()),
            "close_max": float(source_data["Close"].max()),
            "total_records": len(source_data)
        }
        print("✅ Stats calculated successfully")
        return stats
    except Exception as e:
        print(f"❌ Error in get_stats: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Error getting stats: {str(e)}")

@app.get("/indicators")
def get_indicators(frame: str = Query("1m"), index: int = Query(0)):
    if frame not in allowed_frames:
        raise HTTPException(status_code=400, detail="Unsupported timeframe.")
    
    # ดึงข้อมูลจาก MT5 หรือ CSV backup
    source_data = get_data_source(frame, count=max(index + 100, 1000))
    
    if frame == "1m":
        df = source_data.iloc[:index+1].copy()
    else:
        df = resample_data(source_data.iloc[:index+1], frame).copy()
    df = df.reset_index()
    df.columns = [col.lower() for col in df.columns]
    
    swing = smc.smc.swing_highs_lows(df, swing_length=50)
    fvg = smc.smc.fvg(df, join_consecutive=False)
    bos_choch = smc.smc.bos_choch(df, swing, close_break=True)
    ob = smc.smc.ob(df, swing, close_mitigation=False)
    liquidity = smc.smc.liquidity(df, swing, range_percent=0.01)
    sessions = smc.smc.sessions(df, session="Custom", start_time="09:30", end_time="16:00", time_zone="UTC")
    retracements = smc.smc.retracements(df, swing)
    
    result = {
        "timeframe": frame,
        "data": {
            "ohlc": df.to_dict(orient="records"),
            "swing": swing.to_dict(orient="records"),
            "fvg": fvg.to_dict(orient="records"),
            "bos_choch": bos_choch.to_dict(orient="records"),
            "ob": ob.to_dict(orient="records"),
            "liquidity": liquidity.to_dict(orient="records"),
            "sessions": sessions.to_dict(orient="records"),
            "retracements": retracements.to_dict(orient="records")
        }
    }
    
    sanitized_result = convert_and_sanitize(result)
    
    return jsonable_encoder(sanitized_result)

@app.post("/send-to-n8n")
async def send_market_data_to_n8n(
    frame: str = Query("1m"),
    index: int = Query(0),
    include_image: bool = Query(False, description="สร้างและรวมรูปภาพด้วยหรือไม่"),
    chart_candles: int = Query(50, description="จำนวนแท่งเทียนที่จะแสดงในกราฟ (10-200)"),
    base_url: str = Query("https://0456300bab3e.ngrok-free.app", description="Base URL สำหรับรูปภาพ (เช่น https://your-ngrok-url.ngrok.io)")
):
    """
    สร้างข้อมูลตลาดและคืนกลับมาโดยตรง (รองรับ MetaTrader5 live data)
    
    Parameters:
    - frame: timeframe (1m, 15m, 1h, 4h, 1d, 1w)
    - index: จำนวนแท่งข้อมูลที่ต้องการ
    - include_image: สร้างรูปภาพกราฟหรือไม่
    - chart_candles: จำนวนแท่งเทียนที่แสดงในรูป (default: 50)
    - base_url: Base URL สำหรับสร้าง image URL (default: http://localhost:8000)
    """
    try:
        print(f"🚀 Endpoint called: frame={frame}, index={index}, include_image={include_image}, chart_candles={chart_candles}")
        
        # จำกัด chart_candles ไว้ในช่วงที่เหมาะสม
        chart_candles = max(10, min(200, chart_candles))
        
        # ตรวจสอบ timeframe
        if frame not in allowed_frames:
            raise HTTPException(status_code=400, detail="Unsupported timeframe.")

        print("📊 Getting data source...")
        # ดึงข้อมูลจาก MT5 หรือ CSV backup
        source_data = get_data_source(frame, count=max(index + 100, 1000))
        print(f"📈 Source data: {len(source_data)} records, latest: {source_data.index[-1]}")
        
        if index >= len(source_data):
            raise HTTPException(status_code=400, detail=f"Index {index} exceeds data length {len(source_data)}")

        # เตรียมข้อมูล - ดึงจากท้ายสุด (แท่งล่าสุด)
        if frame == "1m":
            df = source_data.iloc[-(index+1):].copy()  # ✅ ดึง index+1 แท่งล่าสุด
        else:
            df = resample_data(source_data.iloc[-(index+1):], frame).copy()
            
        print(f"🔄 Processed data: {len(df)} records")

        df = df.reset_index()
        df.columns = [col.lower() for col in df.columns]

        # คำนวณ Indicators
        print("📈 Calculating indicators...")
        swing = smc.smc.swing_highs_lows(df, swing_length=50)
        fvg = smc.smc.fvg(df, join_consecutive=False)
        bos_choch = smc.smc.bos_choch(df, swing, close_break=True)
        ob = smc.smc.ob(df, swing, close_mitigation=False)
        liquidity = smc.smc.liquidity(df, swing, range_percent=0.01)
        sessions = smc.smc.sessions(df, session="Custom", start_time="09:30", end_time="16:00", time_zone="UTC")
        retracements = smc.smc.retracements(df, swing)

        # สร้าง Merged Format - แต่ละ candle มี indicators ทั้งหมดใน object เดียว
        print("🔄 Building merged format...")
        merged_candles = []
        
        for i in range(len(df)):
            candle = {
                "date": df["date"].iloc[i].isoformat() if pd.notna(df["date"].iloc[i]) else None,
                "open": float(df["open"].iloc[i]) if pd.notna(df["open"].iloc[i]) else None,
                "high": float(df["high"].iloc[i]) if pd.notna(df["high"].iloc[i]) else None,
                "low": float(df["low"].iloc[i]) if pd.notna(df["low"].iloc[i]) else None,
                "close": float(df["close"].iloc[i]) if pd.notna(df["close"].iloc[i]) else None,
                "volume": float(df["volume"].iloc[i]) if pd.notna(df["volume"].iloc[i]) else 0,
                
                # FVG object
                "fvg": {
                    "FVG": float(fvg["FVG"].iloc[i]) if not pd.isna(fvg["FVG"].iloc[i]) else None,
                    "Top": float(fvg["Top"].iloc[i]) if not pd.isna(fvg["Top"].iloc[i]) else None,
                    "Bottom": float(fvg["Bottom"].iloc[i]) if not pd.isna(fvg["Bottom"].iloc[i]) else None,
                    "MitigatedIndex": float(fvg["MitigatedIndex"].iloc[i]) if not pd.isna(fvg["MitigatedIndex"].iloc[i]) else None
                },
                
                # BOS/CHOCH object
                "bos_choch": {
                    "BOS": float(bos_choch["BOS"].iloc[i]) if not pd.isna(bos_choch["BOS"].iloc[i]) else None,
                    "CHOCH": float(bos_choch["CHOCH"].iloc[i]) if not pd.isna(bos_choch["CHOCH"].iloc[i]) else None,
                    "Level": float(bos_choch["Level"].iloc[i]) if not pd.isna(bos_choch["Level"].iloc[i]) else None,
                    "BrokenIndex": float(bos_choch["BrokenIndex"].iloc[i]) if not pd.isna(bos_choch["BrokenIndex"].iloc[i]) else None
                },
                
                # Order Block object
                "ob": {
                    "OB": float(ob["OB"].iloc[i]) if not pd.isna(ob["OB"].iloc[i]) and ob["OB"].iloc[i] != 0 else None,
                    "Top": float(ob["Top"].iloc[i]) if not pd.isna(ob["Top"].iloc[i]) else None,
                    "Bottom": float(ob["Bottom"].iloc[i]) if not pd.isna(ob["Bottom"].iloc[i]) else None,
                    "OBVolume": float(ob["OBVolume"].iloc[i]) if not pd.isna(ob["OBVolume"].iloc[i]) else None,
                    "MitigatedIndex": float(ob["MitigatedIndex"].iloc[i]) if not pd.isna(ob["MitigatedIndex"].iloc[i]) else None,
                    "Percentage": float(ob["Percentage"].iloc[i]) if not pd.isna(ob["Percentage"].iloc[i]) else None
                },
                
                # Liquidity object
                "liquidity": {
                    "Liquidity": float(liquidity["Liquidity"].iloc[i]) if not pd.isna(liquidity["Liquidity"].iloc[i]) else None,
                    "Level": float(liquidity["Level"].iloc[i]) if not pd.isna(liquidity["Level"].iloc[i]) else None,
                    "End": float(liquidity["End"].iloc[i]) if not pd.isna(liquidity["End"].iloc[i]) else None,
                    "Swept": float(liquidity["Swept"].iloc[i]) if not pd.isna(liquidity["Swept"].iloc[i]) else None
                },
                
                # Session object
                "session": {
                    "Active": int(sessions["Active"].iloc[i]) if not pd.isna(sessions["Active"].iloc[i]) else 0,
                    "High": float(sessions["High"].iloc[i]) if not pd.isna(sessions["High"].iloc[i]) else 0.0,
                    "Low": float(sessions["Low"].iloc[i]) if not pd.isna(sessions["Low"].iloc[i]) else 0.0
                },
                
                # Retracement object
                "retracement": {
                    "Direction": int(retracements["Direction"].iloc[i]) if not pd.isna(retracements["Direction"].iloc[i]) else 0,
                    "CurrentRetracement%": float(retracements["CurrentRetracement%"].iloc[i]) if not pd.isna(retracements["CurrentRetracement%"].iloc[i]) else 0.0,
                    "DeepestRetracement%": float(retracements["DeepestRetracement%"].iloc[i]) if not pd.isna(retracements["DeepestRetracement%"].iloc[i]) else 0.0
                }
            }
            merged_candles.append(candle)

        # สร้าง chart image (optional)
        image_url = None
        if include_image:
            try:
                print(f"📊 Generating chart image with {chart_candles} candles...")
                print(f"🌐 Using base URL: {base_url}")
                image_result = generate_chart_image_fast(
                    df, swing, fvg, bos_choch, ob, liquidity,
                    frame=frame, save_to_file=True, window=chart_candles, base_url=base_url
                )
                if image_result:
                    image_url = image_result
                    print(f"✅ Chart image generated: {image_url}")
                else:
                    print(f"⚠️  Chart generation failed")
            except Exception as e:
                print(f"❌ Chart generation error: {str(e)}")

        # สร้าง response ในรูปแบบ Merged Format
        response_data = {
            "timeframe": frame,
            "candles": merged_candles
        }

        # เพิ่ม image_url ถ้ามี
        if image_url:
            response_data["image_url"] = image_url
            
        print("✅ Response prepared successfully")
        return jsonable_encoder(response_data)

    except Exception as e:
        print(f"❌ Error in send_market_data_to_n8n: {str(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Internal server error: {str(e)}")

# Helper endpoints
@app.get("/chart-cache-info")
async def get_chart_cache_info():
    """ดูข้อมูล image cache"""
    return get_cache_info()

@app.post("/clear-chart-cache")
async def clear_chart_cache_endpoint():
    """ลบ image cache ทั้งหมด"""
    import shutil
    import os
    try:
        if os.path.exists("images"):
            shutil.rmtree("images")
            os.makedirs("images")
        return {"status": "Cache cleared successfully"}
    except Exception as e:
        return {"status": f"Error clearing cache: {str(e)}"}

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)