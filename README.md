# Smart Money Concepts (SMC) Backend API

> FastAPI server for Smart Money Concepts trading indicators with MetaTrader5 integration

## 📋 Overview

Backend API server สำหรับคำนวณและแสดงผล Smart Money Concepts indicators พร้อม n8n webhook integration

**Stack**: FastAPI + Python + Plotly + MetaTrader5

## 🚀 Quick Start

### Recommended: Using Virtual Environment

```bash
cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate


# Install dependencies
pip install -r requirements.txt

#ถ้า error ให้ update pip  
python.exe -m pip install --upgrade pip

# ข้อควรระวัง # ===== MetaTrader5 Configuration =====
# MT5_SYMBOL = "XAUUSD"  # Gold/USD ต้องใช้ SYMBOL ตาม ที่ broker กำหนด

# Start server
uvicorn main_fixed:app --reload --host 0.0.0.0 --port 8000
```

### Alternative: Direct Installation (Not Recommended)

```bash
cd backend
pip install -r requirements.txt
uvicorn main_fixed:app --reload --host 0.0.0.0 --port 8000
```

Server runs at: `http://localhost:8000`

**Note**: Using a virtual environment is strongly recommended to avoid conflicts with system-wide Python packages.

## 📁 Project Structure

```
smc_clean/
├── backend/                    # FastAPI server (62 KB)
│   ├── main_fixed.py          # ⭐ Production server (21 KB)
│   ├── chart_optimizer.py     # Performance optimization (22 KB)
│   ├── requirements.txt       # Python dependencies
│   ├── .gitignore            # Git ignore rules
│   └── README.md             # Backend documentation
│
└── [Documentation files]      # Setup guides
```

**Total Size**: 96 KB (backend only, ready to deploy)

## ✨ Features

### Core Features
- **Smart Money Indicators**: FVG, Swing Points, BOS/CHOCH, Order Blocks, Liquidity, Sessions
- **Multi-timeframe Support**: 1m, 15m, 4h, 1d, 1w
- **Plotly Charts**: Interactive chart JSON + PNG export
- **Bar Replay**: Progressive data rendering

### Data Sources
- **Live Data**: MetaTrader5 real-time XAUUSD (Windows only)
- **Auto Fallback**: CSV historical data when MT5 unavailable
- **Hybrid Source**: Intelligent switching

### Integrations
- **n8n Webhook**: Send market data + chart images
- **Chart Optimizer**: 70-80% performance improvement
- **Base64 Images**: PNG export for automation

## 🔧 API Endpoints

### Core Data
```bash
GET  /data?frame={tf}&index={idx}           # Raw OHLCV data
GET  /indicators?frame={tf}&index={idx}     # SMC indicators
GET  /graphs?frame={tf}&index={idx}         # Plotly chart JSON
GET  /timeframes                            # Supported timeframes
GET  /stats                                 # Dataset statistics
```

### n8n Integration
```bash
GET  /test-n8n                              # Test webhook
POST /send-to-n8n?frame={tf}&index={idx}   # Send data + image
POST /indicators-with-n8n?frame={tf}       # Send indicators only
```

### Parameters
- `frame`: Timeframe (1m, 15m, 4h, 1d, 1w)
- `index`: Bar index (0 to max bars)
- `send_async`: Background task (true/false)
- `include_image`: Include chart PNG (true/false)

## 📊 Usage Examples

### Get Data
```bash
# OHLCV data
curl "http://localhost:8000/data?frame=1m&index=100"

# Indicators
curl "http://localhost:8000/indicators?frame=15m&index=500"

# Chart JSON
curl "http://localhost:8000/graphs?frame=4h&index=1000"
```

### Send to n8n
```bash
# Async (fast, no wait)
curl -X POST "http://localhost:8000/send-to-n8n?frame=1m&index=1000&send_async=true"

# Without image (faster)
curl -X POST "http://localhost:8000/send-to-n8n?frame=1m&index=1000&include_image=false"
```

## ⚙️ Configuration

### MetaTrader5 Setup (Optional, Windows Only)

1. Install MT5 terminal from MetaQuotes
2. Login to trading account
3. Keep terminal running for live data
4. Auto-fallback to CSV if unavailable

## 📦 Dependencies

```txt
fastapi==0.109.0          # Web framework
uvicorn[standard]==0.27.0 # ASGI server
pandas==2.2.0             # Data processing
numpy==1.26.3             # Numerical operations
smartmoneyconcepts==1.0.4 # SMC indicators
plotly==5.18.0            # Chart generation
kaleido==0.2.1            # PNG export
requests==2.31.0          # HTTP client (n8n)
python-dotenv==1.0.1      # (Not used, can be removed)
```

**Optional**: `MetaTrader5` (Windows only, install separately)

## 🚨 Important Notes

### Use main_fixed.py
```bash
# ✅ Correct - Stable version
uvicorn main_fixed:app --reload

# ❌ Wrong - Old version (crashes)
uvicorn main:app --reload
```

### Data Source
- **Primary**: MetaTrader5 live data (Windows + MT5 terminal)
- **Fallback**: CSV files (automatic when MT5 unavailable)
- **No manual setup needed**: Auto-detection and fallback

### Performance
- Chart generation: 2-3 seconds (with optimizer)
- Use `include_image=false` for faster responses
- Async mode recommended for n8n integration

## 🐛 Troubleshooting

### ModuleNotFoundError
```bash
pip install -r requirements.txt
```

### Server Crashes
```bash
# Make sure using main_fixed.py
uvicorn main_fixed:app --reload
```

### MT5 Not Available
```bash
# Normal - app uses CSV fallback automatically
# No action needed, works fine without MT5
```

### n8n Endpoint
```bash
# n8n integration is built-in, no configuration needed
# Use the /send-to-n8n endpoint directly
curl -X POST "http://localhost:8000/send-to-n8n?frame=1m&index=1000"
```

## 📚 Documentation

- `backend/README.md` - Complete API documentation
- `QUICK_START.md` - 5-minute setup guide
- `MIGRATION_SUMMARY.md` - Project organization details

## 🎯 Next Steps

### Development
1. Test endpoints: `curl http://localhost:8000/stats`
2. Configure n8n webhook (optional)
3. Add custom indicators
4. Deploy to cloud

### Deployment
```bash
# Production
uvicorn main_fixed:app --host 0.0.0.0 --port 8000

# With workers
uvicorn main_fixed:app --host 0.0.0.0 --port 8000 --workers 4
```

### Integration
- Connect to frontend application
- Setup n8n automation workflows
- Configure MetaTrader5 (Windows)
- Add custom data sources

## 📝 Version History

- **October 2025**: MT5 integration, n8n webhook, chart optimizer
- **Current**: Backend-only deployment ready

## 🔐 Security Notes

- CORS configured for all origins (update for production)
- No authentication (add for production use)
- Input validation on all endpoints
- Git ignore rules for sensitive files

## Credits & Acknowledgments

This project uses the following open-source library:

- **[smart-money-concepts](https://github.com/joshyattridge/smart-money-concepts)** by [@joshyattridge](https://github.com/joshyattridge)
  - SMC indicators calculation library
  - License: MIT
  - Used for: FVG, Swing Points, BOS/CHOCH, Order Blocks, Liquidity detection

Special thanks to Josh Yattridge for creating and maintaining this excellent library that makes Smart Money Concepts analysis accessible to everyone.

## 📄 License

This project's code is provided as-is. The `smartmoneyconcepts` library is licensed under the MIT License.

---

**Last Updated**: October 24, 2025
**Status**: Production Ready
**Size**: 96 KB (backend only - essential files + LICENSE)
**Server**: Use `main_fixed.py` for stability
