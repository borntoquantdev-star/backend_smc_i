"""
Chart Image Generation Optimizer (FIXED VERSION)
=================================
โมดูลสำหรับสร้างรูปภาพกราฟแบบเร็ว พร้อม caching ที่แก้ไขปัญหาความไม่ตรงกันระหว่างกราฟและข้อมูล JSON

Performance Optimizations:
1. ลดจำนวน traces/shapes (เอาเฉพาะที่สำคัญ)
2. ใช้ kaleido settings ที่เหมาะสม
3. Cache รูปภาพที่เคย generate แล้ว
4. ใช้ lower resolution สำหรับ n8n (ไม่ต้องการ 4K)
5. Simplified layout (ไม่ต้อง render text annotations ทั้งหมด)
6. ✅ ใช้ indicators ที่ส่งมาจาก main แทนการคำนวณใหม่
"""

import hashlib
import time
import os
from typing import Optional, Dict, Any
import plotly.graph_objects as go
import plotly.io as pio
import pandas as pd
import numpy as np
from functools import lru_cache

# แก้ไข Kaleido configuration
try:
    import kaleido
    # ตั้งค่า kaleido ให้ใช้ default plotlyjs
    pio.kaleido.scope.plotlyjs = None
    print("✅ Kaleido configured successfully")
except ImportError:
    print("⚠️  Kaleido not available")
except Exception as e:
    print(f"⚠️  Kaleido config warning: {str(e)}")

# Global cache สำหรับรูปภาพ
_IMAGE_CACHE: Dict[str, str] = {}
_CACHE_MAX_SIZE = 20  # เก็บ 20 images ล่าสุด


def generate_cache_key(df: pd.DataFrame, frame: str, indicators_hash: str) -> str:
    """สร้าง cache key จาก dataframe + timeframe + indicators"""
    # ใช้ last candle timestamp + frame + indicators hash
    last_timestamp = df["date"].iloc[-1].isoformat() if len(df) > 0 else ""
    data_hash = f"{last_timestamp}_{frame}_{indicators_hash}_{len(df)}"
    return hashlib.md5(data_hash.encode()).hexdigest()


def create_simplified_chart(
    window_df: pd.DataFrame,
    fvg_data: pd.DataFrame,
    swing_data: pd.DataFrame,
    bos_choch_data: pd.DataFrame,
    ob_data: pd.DataFrame,
    liquidity_data: pd.DataFrame,
    width: int = 800,
    height: int = 400
) -> go.Figure:
    """
    สร้างกราฟแบบ simplified สำหรับ n8n (เร็วกว่าปกติ 3-5 เท่า)
    ✅ แก้ไข: ใช้ error handling และตรวจสอบข้อมูลก่อนใช้งาน
    """
    try:
        print(f"📊 Creating chart: df={len(window_df)}, fvg={len(fvg_data)}, swing={len(swing_data)}, bos_choch={len(bos_choch_data)}, ob={len(ob_data)}, liq={len(liquidity_data)}")

        # สร้างกราฟแท่งเทียน
        fig = go.Figure(
            data=[
                go.Candlestick(
                    x=window_df.index,
                    open=window_df["open"],
                    high=window_df["high"],
                    low=window_df["low"],
                    close=window_df["close"],
                    increasing_line_color="#77dd76",
                    decreasing_line_color="#ff6962",
                    name="Price"
                )
            ]
        )

        # === 1. FVG (ทั้งหมด - ให้ตรงกับ JSON data) ===
        try:
            if len(fvg_data) > 0 and "FVG" in fvg_data.columns:
                max_fvg_index = min(len(fvg_data), len(window_df))
                for i in range(max_fvg_index):
                    if not pd.isna(fvg_data["FVG"].iloc[i]) and fvg_data["FVG"].iloc[i] != 0:
                        mitigated_idx = fvg_data["MitigatedIndex"].iloc[i] if "MitigatedIndex" in fvg_data.columns and not pd.isna(fvg_data["MitigatedIndex"].iloc[i]) else 0
                        
                        # แยกสี: mitigated = เทา, active = เหลือง
                        color = 'gray' if mitigated_idx != 0 else 'yellow'
                        opacity = 0.08 if mitigated_idx != 0 else 0.15
                        
                        fig.add_shape(
                            type="rect",
                            x0=window_df.index[i],
                            y0=fvg_data["Bottom"].iloc[i],
                            x1=window_df.index[-1],
                            y1=fvg_data["Top"].iloc[i],
                            line=dict(width=0),
                            fillcolor=color,
                            opacity=opacity,
                        )
        except Exception as fvg_error:
            print(f"⚠️  FVG plotting error: {str(fvg_error)}")

        # === 2. Order Blocks (ทั้งหมด - ให้ตรงกับ JSON data) ===
        try:
            if len(ob_data) > 0 and "OB" in ob_data.columns:
                max_ob_index = min(len(ob_data), len(window_df))
                for i in range(max_ob_index):
                    if not pd.isna(ob_data["OB"].iloc[i]) and ob_data["OB"].iloc[i] != 0:
                        mitigated_idx = ob_data["MitigatedIndex"].iloc[i] if "MitigatedIndex" in ob_data.columns and not pd.isna(ob_data["MitigatedIndex"].iloc[i]) else 0
                        is_bullish = ob_data["OB"].iloc[i] == 1
                        
                        # แยกสี: mitigated = เทา, active = purple/magenta
                        if mitigated_idx != 0:
                            color = "gray"
                            opacity = 0.08
                        else:
                            color = "rgba(128, 0, 128, 0.8)" if is_bullish else "rgba(255, 0, 255, 0.8)"
                            opacity = 0.15
                        
                        fig.add_shape(
                            type="rect",
                            x0=window_df.index[i],
                            y0=ob_data["Bottom"].iloc[i],
                            x1=window_df.index[-1],
                            y1=ob_data["Top"].iloc[i],
                            line=dict(color=color, width=1),
                            fillcolor=color,
                            opacity=opacity,
                        )
        except Exception as ob_error:
            print(f"⚠️  OB plotting error: {str(ob_error)}")

        # === 3. BOS/CHOCH ===
        try:
            if len(bos_choch_data) > 0:
                # BOS
                if "BOS" in bos_choch_data.columns:
                    for i in range(min(len(bos_choch_data), len(window_df))):
                        if not pd.isna(bos_choch_data["BOS"].iloc[i]) and bos_choch_data["BOS"].iloc[i] != 0:
                            level = bos_choch_data["Level"].iloc[i]
                            broken_idx = int(bos_choch_data["BrokenIndex"].iloc[i]) if "BrokenIndex" in bos_choch_data.columns and not pd.isna(bos_choch_data["BrokenIndex"].iloc[i]) else i
                            is_bullish = bos_choch_data["BOS"].iloc[i] == 1
                            color = "lime" if is_bullish else "red"
                            
                            if broken_idx < len(window_df):
                                fig.add_trace(go.Scatter(
                                    x=[window_df.index[i], window_df.index[broken_idx]],
                                    y=[level, level],
                                    mode="lines+text",
                                    line=dict(color=color, width=2),
                                    text=["", "BOS↑" if is_bullish else "BOS↓"],
                                    textposition="top right" if is_bullish else "bottom right",
                                    textfont=dict(size=9, color=color),
                                    showlegend=False
                                ))
                
                # CHOCH
                if "CHOCH" in bos_choch_data.columns:
                    for i in range(min(len(bos_choch_data), len(window_df))):
                        if not pd.isna(bos_choch_data["CHOCH"].iloc[i]) and bos_choch_data["CHOCH"].iloc[i] != 0:
                            level = bos_choch_data["Level"].iloc[i]
                            broken_idx = int(bos_choch_data["BrokenIndex"].iloc[i]) if "BrokenIndex" in bos_choch_data.columns and not pd.isna(bos_choch_data["BrokenIndex"].iloc[i]) else i
                            is_bullish = bos_choch_data["CHOCH"].iloc[i] == 1
                            
                            if broken_idx < len(window_df):
                                fig.add_trace(go.Scatter(
                                    x=[window_df.index[i], window_df.index[broken_idx]],
                                    y=[level, level],
                                    mode="lines+text",
                                    line=dict(color="orange", width=2, dash="dash"),
                                    text=["", "CHoCH↑" if is_bullish else "CHoCH↓"],
                                    textposition="top right" if is_bullish else "bottom right",
                                    textfont=dict(size=8, color="orange"),
                                    showlegend=False
                                ))
        except Exception as bos_error:
            print(f"⚠️  BOS/CHOCH plotting error: {str(bos_error)}")

        # === 4. Liquidity ===
        try:
            if len(liquidity_data) > 0 and "Liquidity" in liquidity_data.columns:
                for i in range(min(len(liquidity_data), len(window_df))):
                    if not pd.isna(liquidity_data["Liquidity"].iloc[i]) and liquidity_data["Liquidity"].iloc[i] != 0:
                        level = liquidity_data["Level"].iloc[i]
                        end_idx = int(liquidity_data["End"].iloc[i]) if "End" in liquidity_data.columns and not pd.isna(liquidity_data["End"].iloc[i]) else len(window_df)-1
                        swept = liquidity_data["Swept"].iloc[i] if "Swept" in liquidity_data.columns else 0
                        is_high = liquidity_data["Liquidity"].iloc[i] == 1
                        
                        color = "gray" if swept != 0 else "gold"
                        
                        if end_idx < len(window_df):
                            fig.add_trace(go.Scatter(
                                x=[window_df.index[i], window_df.index[end_idx]],
                                y=[level, level],
                                mode="lines+text",
                                line=dict(color=color, width=1.5),
                                text=["", "LIQ↑" if is_high else "LIQ↓"],
                                textposition="middle right",
                                textfont=dict(size=8, color=color),
                                showlegend=False
                            ))
        except Exception as liq_error:
            print(f"⚠️  Liquidity plotting error: {str(liq_error)}")

        # === 5. Swing Highs/Lows ===
        try:
            if len(swing_data) > 0 and "HighLow" in swing_data.columns:
                swing_highs_x = []
                swing_highs_y = []
                swing_lows_x = []
                swing_lows_y = []
                
                for i in range(min(len(swing_data), len(window_df))):
                    if not pd.isna(swing_data["HighLow"].iloc[i]):
                        level = swing_data["Level"].iloc[i]
                        if swing_data["HighLow"].iloc[i] == 1:
                            swing_highs_x.append(window_df.index[i])
                            swing_highs_y.append(level)
                        elif swing_data["HighLow"].iloc[i] == -1:
                            swing_lows_x.append(window_df.index[i])
                            swing_lows_y.append(level)
                
                # วาดเส้นเชื่อม
                if swing_highs_x:
                    fig.add_trace(go.Scatter(x=swing_highs_x, y=swing_highs_y, mode="lines+markers",
                                           line=dict(color="rgba(255,0,0,0.3)", width=1),
                                           marker=dict(size=6, color="red", symbol="triangle-down"),
                                           showlegend=False))
                if swing_lows_x:
                    fig.add_trace(go.Scatter(x=swing_lows_x, y=swing_lows_y, mode="lines+markers",
                                           line=dict(color="rgba(0,255,0,0.3)", width=1),
                                           marker=dict(size=6, color="green", symbol="triangle-up"),
                                           showlegend=False))
        except Exception as swing_error:
            print(f"⚠️  Swing plotting error: {str(swing_error)}")

        # Layout optimization
        fig.update_layout(
            xaxis_rangeslider_visible=False,
            showlegend=False,
            margin=dict(l=40, r=40, b=30, t=30),
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(12, 14, 18, 1)",
            font=dict(color="white", size=10),
            width=width,
            height=height,
            hovermode=False,
        )

        fig.update_xaxes(showgrid=False, showticklabels=True)
        fig.update_yaxes(showgrid=False, showticklabels=True)

        return fig

    except Exception as chart_error:
        print(f"❌ Chart creation error: {str(chart_error)}")
        # คืนกราฟพื้นฐานถ้า error
        fig = go.Figure()
        fig.update_layout(
            title="Chart Error",
            width=width,
            height=height
        )
        return fig


def generate_chart_image_fast(
    df: pd.DataFrame,
    swing: pd.DataFrame,
    fvg: pd.DataFrame,
    bos_choch: pd.DataFrame,
    ob: pd.DataFrame,
    liquidity: pd.DataFrame,
    frame: str,
    use_cache: bool = True,
    width: int = 800,
    height: int = 400,
    save_to_file: bool = False,
    base_url: str = "http://localhost:8000",
    window: int = 50
) -> Optional[str]:
    """
    สร้างรูปภาพกราฟแบบเร็ว พร้อม caching
    
    ✅ แก้ไข: ใช้ indicators ที่ส่งมาจาก main_fixed.py แทนการคำนวณใหม่
    """
    import uuid
    from datetime import datetime

    # จำกัด window ไว้ในช่วงที่เหมาะสม
    window = max(10, min(200, window))

    # สร้าง cache key
    indicators_hash = hashlib.md5(
        f"{len(swing)}_{len(fvg)}_{len(bos_choch)}_{len(ob)}_{len(liquidity)}_{window}".encode()
    ).hexdigest()[:8]

    cache_key = generate_cache_key(df, frame, indicators_hash)

    # ตรวจสอบ cache
    if use_cache and cache_key in _IMAGE_CACHE:
        print(f"📸 Using cached image (key: {cache_key[:8]}...)")
        return _IMAGE_CACHE[cache_key]

    try:
        start_time = time.time()

        # เตรียมข้อมูล (ใช้ window ที่กำหนด) - แก้ไขปัญหา index out of range
        try:
            # 🔧 FIX: ถ้า df ใกล้เคียง window (ต่างกันไม่เกิน 2) ให้ใช้ทั้งหมดเพื่อไม่ตัด swing points
            if len(df) <= window + 2:
                # ใช้ข้อมูลทั้งหมด (ไม่ slice) เพื่อไม่ตัด swing points ที่ท้ายข้อมูล
                print(f"📊 Using ALL data: df_len={len(df)} (close to requested window={window})")
                window_df = df.copy()
                window_swing = swing.copy()
                window_fvg = fvg.copy()
                window_bos_choch = bos_choch.copy()
                window_ob = ob.copy()
                window_liquidity = liquidity.copy()
            elif len(df) > window:
                # คำนวณ actual_window ที่ปลอดภัย
                min_len = min(len(swing), len(fvg), len(bos_choch), len(ob), len(liquidity))
                actual_window = min(window, min_len, len(df))
                
                print(f"📊 Window calculation: requested={window}, df_len={len(df)}, indicators_min_len={min_len}, actual_window={actual_window}")
                print(f"📊 Indicator lengths BEFORE slice: swing={len(swing)}, fvg={len(fvg)}, bos_choch={len(bos_choch)}, ob={len(ob)}, liquidity={len(liquidity)}")
                
                if actual_window <= 0:
                    print(f"❌ Invalid window size: {actual_window}")
                    return None
                
                # แสดง N candles แรก
                window_df = df.iloc[:actual_window].copy()
                window_swing = swing.iloc[:actual_window].copy() if len(swing) >= actual_window else swing.copy()
                window_fvg = fvg.iloc[:actual_window].copy() if len(fvg) >= actual_window else fvg.copy()
                window_bos_choch = bos_choch.iloc[:actual_window].copy() if len(bos_choch) >= actual_window else bos_choch.copy()
                window_ob = ob.iloc[:actual_window].copy() if len(ob) >= actual_window else ob.copy()
                window_liquidity = liquidity.iloc[:actual_window].copy() if len(liquidity) >= actual_window else liquidity.copy()
                
                print(f"📊 Indicator lengths AFTER slice: swing={len(window_swing)}, fvg={len(window_fvg)}, bos_choch={len(window_bos_choch)}, ob={len(window_ob)}, liquidity={len(window_liquidity)}")
                print(f"🎯 Using FIRST {actual_window} candles (index 0-{actual_window-1})")
            else:
                window_df = df.copy()
                window_swing = swing.copy()
                window_fvg = fvg.copy()
                window_bos_choch = bos_choch.copy()
                window_ob = ob.copy()
                window_liquidity = liquidity.copy()

            # แปลงเป็น datetime index
            if 'date' in window_df.columns:
                window_df["date"] = pd.to_datetime(window_df["date"])
                window_df = window_df.set_index("date")
            
        except Exception as window_error:
            print(f"❌ Window preparation error: {str(window_error)}")
            return None

        # ใช้ indicators ที่ส่งมาแทนการคำนวณใหม่ (แก้ไขปัญหาความไม่ตรงกัน)
        print(f"📊 Using existing indicators (ตรงกับ JSON data แล้ว)")
        
        # สร้างกราฟแบบ simplified
        fig = create_simplified_chart(
            window_df, window_fvg, window_swing, window_bos_choch,
            window_ob, window_liquidity, width, height
        )

        chart_time = time.time() - start_time
        print(f"⚡ Chart created in {chart_time:.2f}s")

        # แปลงเป็น PNG - ใช้ matplotlib ก่อนเพื่อความเร็ว
        try:
            import base64
            
            # Primary: ใช้ matplotlib (เร็วที่สุด)
            try:
                print(f"� Trying matplotlib (FASTEST)...")
                from chart_matplotlib_fast import create_fast_chart_matplotlib
                
                result = create_fast_chart_matplotlib(
                    window_df, window_fvg, window_swing, window_bos_choch,
                    window_ob, window_liquidity, width, height, save_to_file, base_url, frame
                )
                
                if result:
                    total_time = time.time() - start_time
                    print(f"✅ Using matplotlib (total: {total_time:.2f}s)")
                    
                    if use_cache:
                        _IMAGE_CACHE[cache_key] = result
                        if len(_IMAGE_CACHE) > _CACHE_MAX_SIZE:
                            oldest_key = next(iter(_IMAGE_CACHE))
                            del _IMAGE_CACHE[oldest_key]
                    
                    return result
                
            except Exception as mpl_error:
                print(f"⚠️  Matplotlib failed: {str(mpl_error)}")

            # Fallback: ลองใช้ kaleido (ช้า แต่คุณภาพดี)
            try:
                print(f"📊 Fallback to kaleido (slower but better quality)...")
                
                # ตั้งค่า kaleido engine แบบปลอดภัย
                pio.kaleido.scope.plotlyjs = None  # ใช้ default plotlyjs
                
                img_bytes = pio.to_image(
                    fig,
                    format="png",
                    width=width,
                    height=height,
                    engine="kaleido"
                )

                total_time = time.time() - start_time
                print(f"✅ Using kaleido (total: {total_time:.2f}s, size: {len(img_bytes)//1024}KB)")

                if save_to_file:
                    # สร้าง images directory ถ้ายังไม่มี
                    os.makedirs("images", exist_ok=True)
                    
                    # บันทึกเป็นไฟล์
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    filename = f"chart_{frame}_{timestamp}_{str(uuid.uuid4())[:8]}.png"
                    filepath = os.path.join("images", filename)
                    
                    with open(filepath, 'wb') as f:
                        f.write(img_bytes)
                    
                    image_url = f"{base_url}/images/{filename}"
                    print(f"💾 Image saved to: {filepath}")
                    print(f"🔗 Image URL: {image_url}")
                    
                    if use_cache:
                        _IMAGE_CACHE[cache_key] = image_url
                        if len(_IMAGE_CACHE) > _CACHE_MAX_SIZE:
                            oldest_key = next(iter(_IMAGE_CACHE))
                            del _IMAGE_CACHE[oldest_key]
                    
                    return image_url
                else:
                    # คืน base64
                    img_base64 = base64.b64encode(img_bytes).decode('utf-8')
                    img_data_uri = f"data:image/png;base64,{img_base64}"

                    if use_cache:
                        _IMAGE_CACHE[cache_key] = img_data_uri
                        if len(_IMAGE_CACHE) > _CACHE_MAX_SIZE:
                            oldest_key = next(iter(_IMAGE_CACHE))
                            del _IMAGE_CACHE[oldest_key]

                    return img_data_uri

            except Exception as kaleido_error:
                print(f"⚠️  Kaleido failed: {str(kaleido_error)}")
                
                # Fallback 1: ลองใช้ kaleido แบบ basic (เร็วกว่า)
                try:
                    print(f"📊 Trying kaleido fallback (basic - fast)...")
                    img_bytes = fig.to_image(format="png", width=width, height=height, engine="orca")
                    
                    if save_to_file:
                        os.makedirs("images", exist_ok=True)
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"chart_{frame}_{timestamp}_{str(uuid.uuid4())[:8]}.png"
                        filepath = os.path.join("images", filename)
                        
                        with open(filepath, 'wb') as f:
                            f.write(img_bytes)
                        
                        image_url = f"{base_url}/images/{filename}"
                        print(f"✅ Using orca engine - saved: {image_url}")
                        return image_url
                    else:
                        img_base64 = base64.b64encode(img_bytes).decode('utf-8')
                        return f"data:image/png;base64,{img_base64}"
                        
                except Exception as orca_error:
                    print(f"⚠️  Orca failed: {str(orca_error)}")
                
                # Fallback 2: ข้าม image generation แต่ส่งข้อมูลต่อ
                print(f"⚠️  All image engines failed - skipping image generation")
                print(f"� Chart data is ready, just no image rendering")
                return None  # ส่งข้อมูล JSON โดยไม่มีรูป

        except Exception as render_error:
            print(f"❌ Image rendering failed: {str(render_error)}")
            return None

    except Exception as e:
        print(f"❌ Chart generation failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return None


def clear_image_cache():
    """ลบ cache ทั้งหมด"""
    global _IMAGE_CACHE
    _IMAGE_CACHE.clear()
    print("🗑️  Image cache cleared")


def get_cache_info() -> Dict[str, Any]:
    """ดูข้อมูล cache"""
    return {
        "cached_images": len(_IMAGE_CACHE),
        "max_size": _CACHE_MAX_SIZE,
        "cache_keys": list(_IMAGE_CACHE.keys())
    }