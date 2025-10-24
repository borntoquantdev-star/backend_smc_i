# Backend - FastAPI Server

FastAPI server สำหรับ Smart Money Concepts trading indicators

## 🚀 Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Configure n8n (optional)
cp .env.example .env
# Edit N8N_WEBHOOK_URL in .env

# Start server
uvicorn main_fixed:app --reload --host 0.0.0.0 --port 8000
```

## 📁 Files Overview

### Main Server
- **`main_fixed.py`** (21 KB) - ⭐ **USE THIS** - Stable production server
  - All API endpoints
  - MetaTrader5 integration with auto-fallback
  - n8n webhook integration
  - Smart Money Concepts indicators

### Supporting Modules
- **`chart_optimizer.py`** (22 KB) - Chart performance optimizer
  - 70-80% complexity reduction
  - Image caching system
  - 5-10s → 2-3s generation time

- **`n8n_webhook.py`** (12 KB) - n8n integration module
  - Webhook communication
  - Async/sync modes
  - Base64 image encoding

- **`chart_mpl.py`** (9 KB) - Matplotlib chart generator
  - Alternative charting backend
  - PNG export utilities

### Configuration
- **`requirements.txt`** - Python dependencies
- **`.env.example`** - Configuration template
- **`.gitignore`** - Git ignore rules

## 🔌 API Endpoints

### Data Endpoints
```
GET  /data?frame={tf}&index={idx}           # Raw OHLCV data
GET  /indicators?frame={tf}&index={idx}     # SMC indicators
GET  /graphs?frame={tf}&index={idx}         # Plotly chart JSON
GET  /graph?frame={tf}                      # Full dataset chart
GET  /timeframes                            # Supported timeframes
GET  /stats                                 # Dataset statistics
```

### n8n Webhook Endpoints
```
GET  /test-n8n                              # Test connection
POST /send-to-n8n?frame={tf}&index={idx}   # Send data + image
POST /indicators-with-n8n?frame={tf}       # Send indicators only
```

### Parameters
- `frame`: Timeframe (1m, 15m, 4h, 1d, 1w)
- `index`: Bar index (0 to max bars)
- `send_async`: Background task (true/false)
- `include_image`: Include chart PNG (true/false)

## 🎯 Key Features

### Data Sources
1. **MetaTrader5** (Primary, Windows only)
   - Live XAUUSD data
   - Auto-initialization
   - Real-time updates

2. **CSV Fallback** (Automatic)
   - Historical data from `../data/output_fixed1.csv`
   - Auto-switches when MT5 unavailable
   - Seamless integration

### Smart Money Indicators
- **FVG** (Fair Value Gaps)
- **Swing Highs/Lows**
- **BOS/CHOCH** (Break of Structure)
- **Order Blocks**
- **Liquidity Pools**
- **Trading Sessions**
- **Retracements**

### Chart Generation
- **Plotly Charts**: Interactive JSON format
- **Image Export**: Base64 PNG (800x400px)
- **Optimization**: Automatic complexity reduction
- **Caching**: Image cache for performance

## ⚙️ Configuration

### Environment Variables (`.env`)

```env
# n8n Webhook URL
N8N_WEBHOOK_URL=https://your-n8n-instance.com/webhook/smc

# Optional: Request timeout (seconds)
N8N_REQUEST_TIMEOUT=30
```

### MetaTrader5 Setup (Optional)

**Requirements**:
- Windows OS
- MT5 terminal installed
- Active trading account (demo or live)

**Setup**:
1. Install MT5 from MetaQuotes
2. Login to account
3. Keep terminal running
4. Application auto-detects

**Note**: Application automatically falls back to CSV if MT5 unavailable

## 📦 Dependencies

```txt
fastapi==0.109.0          # Web framework
uvicorn[standard]==0.27.0 # ASGI server
pandas==2.2.0             # Data manipulation
numpy==1.26.3             # Numerical operations
smartmoneyconcepts==1.0.4 # SMC indicators
plotly==5.18.0            # Charts
kaleido==0.2.1            # Image export
requests==2.31.0          # HTTP client
python-dotenv==1.0.1      # Environment config
```

**Optional**:
- `MetaTrader5` - Live data (install separately on Windows)

## 🛠️ Usage Examples

### Start Server
```bash
uvicorn main_fixed:app --reload --host 0.0.0.0 --port 8000
```

### Test Endpoints
```bash
# Get data
curl "http://localhost:8000/data?frame=1m&index=100"

# Get indicators
curl "http://localhost:8000/indicators?frame=15m&index=500"

# Test n8n connection
curl "http://localhost:8000/test-n8n"

# Send to n8n (async, no image for speed)
curl -X POST "http://localhost:8000/send-to-n8n?frame=1m&index=1000&send_async=true&include_image=false"
```

### Python Usage
```python
from main_fixed import get_data_source, get_mt5_data

# Get data (auto-source selection)
df = get_data_source(frame='1m', count=100)

# Force MT5 data
df_mt5 = get_mt5_data(symbol='XAUUSD', timeframe='1m', count=100)
```

## 🔧 Development

### Code Structure
```python
# main_fixed.py structure:

# 1. Data Source Functions
init_mt5()                          # Initialize MT5
get_mt5_data()                      # Fetch MT5 data
get_data_source()                   # Hybrid source

# 2. Data Processing
resample_data()                     # Timeframe conversion
convert_and_sanitize()              # JSON sanitization

# 3. Indicator Calculations
compute_indicators()                # SMC indicators

# 4. Chart Generation
create_plotly_chart()               # Plotly figure
add_FVG(), add_swing_highs_lows()   # Indicator overlays

# 5. API Endpoints
@app.get("/data")                   # Data endpoint
@app.get("/indicators")             # Indicators endpoint
@app.post("/send-to-n8n")          # n8n webhook
```

### Adding New Timeframes
1. Update `allowed_frames` list
2. Add resampling rule to `resample_data()`
3. Test with `/data?frame=NEW_TF`

### Adding New Indicators
1. Compute in `compute_indicators()`
2. Create `add_NEW_indicator()` function
3. Call in chart generation
4. Test with `/indicators` endpoint

## 🚨 Troubleshooting

### Server Crashes
- **Issue**: Server stops after first request
- **Solution**: Ensure using `main_fixed.py` not `main.py`
- **Cause**: Threading conflicts in older version

### MT5 Connection Failed
- **Issue**: "MT5 not available" message
- **Check**:
  1. Windows OS? (MT5 Windows-only)
  2. MT5 terminal running?
  3. Logged into account?
- **Fallback**: Automatically uses CSV

### Image Generation Slow
- **Issue**: Chart generation takes 5-10 seconds
- **Solutions**:
  1. Use `chart_optimizer.py` (already integrated)
  2. Set `include_image=false` in requests
  3. Reduce image resolution in code

### n8n Connection Failed
- **Issue**: "N8N_WEBHOOK_URL not configured"
- **Solution**: Create `.env` from `.env.example`
- **Check**: n8n instance running and URL correct

## 📊 Performance

### Optimization Techniques
- Chart optimizer: 70-80% complexity reduction
- Image caching: Repeated requests ~instant
- Async operations: Non-blocking n8n sends
- Data windowing: Limited candles per request

### Benchmarks
- Data endpoint: <100ms
- Indicators: <500ms
- Chart JSON: <1s
- Chart image (optimized): 2-3s
- Chart image (original): 5-10s

## 🔐 Security

- `.env` file git-ignored (contains webhook URLs)
- CORS restricted to `localhost:3000`
- No authentication (development mode)
- Input validation on all endpoints

## 📝 Notes

- Use `main_fixed.py` for stability
- MT5 is optional (auto-fallback to CSV)
- Chart optimizer automatically enabled
- Image caching cleared on restart

---

**File**: `main_fixed.py` (21 KB)
**Status**: Production Ready
**Last Updated**: October 2025
