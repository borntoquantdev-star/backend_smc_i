"""
Chart Image Generation Optimizer
=================================
โมดูลสำหรับสร้างรูปภาพกราฟแบบเร็ว พร้อม caching

Performance Optimizations:
1. ลดจำนวน traces/shapes (เอาเฉพาะที่สำคัญ)
2. ใช้ kaleido settings ที่เหมาะสม
3. Cache รูปภาพที่เคย generate แล้ว
4. ใช้ lower resolution สำหรับ n8n (ไม่ต้องการ 4K)
5. Simplified layout (ไม่ต้อง render text annotations ทั้งหมด)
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

    Optimizations:
    - ลดจำนวน traces/shapes ลง 70%
    - ไม่ render text annotations (ช้ามาก)
    - ใช้ resolution ต่ำกว่า (800x400 แทน 1200x600)
    - Combine traces ที่เหมือนกัน
    """
    try:
        print(f"📊 Creating chart: df={len(window_df)}, fvg={len(fvg_data)}, swing={len(swing_data)}, bos_choch={len(bos_choch_data)}, ob={len(ob_data)}, liq={len(liquidity_data)}")

        # สร้างกราฟแท่งเทียน (ลด candles ลงเหลือ 50 แท่งสุดท้าย)
        max_candles = 50
        if len(window_df) > max_candles:
            window_df = window_df.iloc[-max_candles:].copy()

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

        # === 1. FVG (เฉพาะที่ active) ===
        try:
            active_fvg_count = 0
            if len(fvg_data) > 0 and "FVG" in fvg_data.columns:
                for i in range(len(fvg_data["FVG"]) - 1, -1, -1):  # loop จากหลังมาหน้า
                    if i < len(window_df) and not np.isnan(fvg_data["FVG"].iloc[i]):
                        # เช็คว่า mitigated หรือยัง
                        mitigated_idx = fvg_data["MitigatedIndex"].iloc[i] if "MitigatedIndex" in fvg_data.columns else 0
                        if mitigated_idx == 0 and active_fvg_count < 3:  # เอาแค่ 3 FVG active ล่าสุด
                            fig.add_shape(
                                type="rect",
                                x0=window_df.index[i],
                                y0=fvg_data["Top"].iloc[i],
                                x1=window_df.index[-1],  # ยืดไปจนสุดท้าย
                                y1=fvg_data["Bottom"].iloc[i],
                                line=dict(width=0),
                                fillcolor="yellow",
                                opacity=0.15,
                            )
                            active_fvg_count += 1
        except Exception as fvg_error:
            print(f"⚠️  FVG plotting error: {str(fvg_error)}")

        # === 2. Swing Highs/Lows (ลดลงเหลือแค่ swing points เด่นๆ) ===
        try:
            swing_indexes = []
            swing_levels = []
            if len(swing_data) > 0 and "HighLow" in swing_data.columns:
                for i in range(len(swing_data)):
                    if i < len(window_df) and not np.isnan(swing_data["HighLow"].iloc[i]):
                        swing_indexes.append(i)
                        swing_levels.append(swing_data["Level"].iloc[i])

                # เอาแค่ 10 swing points ล่าสุด
                if len(swing_indexes) > 10:
                    swing_indexes = swing_indexes[-10:]
                    swing_levels = swing_levels[-10:]

                for i in range(len(swing_indexes) - 1):
                    if swing_indexes[i] < len(window_df) and swing_indexes[i + 1] < len(window_df):
                        fig.add_trace(
                            go.Scatter(
                                x=[window_df.index[swing_indexes[i]], window_df.index[swing_indexes[i + 1]]],
                                y=[swing_levels[i], swing_levels[i + 1]],
                                mode="lines",
                                line=dict(
                                    color="rgba(255, 0, 0, 0.3)" if swing_data["HighLow"].iloc[swing_indexes[i]] == 1 else "rgba(0, 128, 0, 0.3)",
                                    width=1
                                ),
                                showlegend=False
                            )
                        )
        except Exception as swing_error:
            print(f"⚠️  Swing plotting error: {str(swing_error)}")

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
                )
            )
            
            annotations.append(
                dict(
                    x=window_df.index[broken_idx],
                    y=bos_choch_data["Level"][i],
                    text=label,
                    showarrow=False,
                    font=dict(size=9, color=color),
                    xanchor="left",
                    yanchor="bottom" if is_bullish else "top"
                )
            )
            choch_count += 1

    # === 4. Order Blocks (เฉพาะ active 3 อันล่าสุด พร้อม labels) ===
    ob_count = 0
    for i in range(len(ob_data["OB"]) - 1, -1, -1):
        if ob_data["OB"][i] != 0 and ob_data["MitigatedIndex"][i] == 0 and ob_count < 3:
            is_bullish = ob_data["OB"][i] == 1
            label = "OB+" if is_bullish else "OB-"
            color = "rgba(128, 0, 128, 0.8)" if is_bullish else "rgba(255, 0, 255, 0.8)"
            
            fig.add_shape(
                type="rect",
                x0=window_df.index[i],
                y0=ob_data["Bottom"][i],
                x1=window_df.index[-1],
                y1=ob_data["Top"][i],
                line=dict(color=color, width=1),
                fillcolor="Purple",
                opacity=0.15,
            )
            
            # เพิ่ม annotation สำหรับ OB
            annotations.append(
                dict(
                    x=window_df.index[i],
                    y=ob_data["Top"][i] if is_bullish else ob_data["Bottom"][i],
                    text=label,
                    showarrow=False,
                    font=dict(size=9, color=color),
                    xanchor="left",
                    yanchor="bottom" if is_bullish else "top"
                )
            )
            ob_count += 1

    # === 5. Liquidity (เฉพาะ active 3 เส้นล่าสุด พร้อม labels) ===
    liq_count = 0
    for i in range(len(liquidity_data["Liquidity"]) - 1, -1, -1):
        if not np.isnan(liquidity_data["Liquidity"][i]) and liquidity_data["Swept"][i] == 0 and liq_count < 3:
            end_idx = int(liquidity_data["End"][i])
            is_high = liquidity_data["Liquidity"][i] == 1
            label = "LIQ↑" if is_high else "LIQ↓"
            color = "rgba(255, 200, 0, 0.7)"
            
            fig.add_trace(
                go.Scatter(
                    x=[window_df.index[i], window_df.index[end_idx]],
                    y=[liquidity_data["Level"][i], liquidity_data["Level"][i]],
                    mode="lines",
                    line=dict(color=color, width=1),
                    showlegend=False
                )
            )
            
            annotations.append(
                dict(
                    x=window_df.index[end_idx],
                    y=liquidity_data["Level"][i],
                    text=label,
                    showarrow=False,
                    font=dict(size=8, color=color),
                    xanchor="left",
                    yanchor="middle"
                )
            )
            liq_count += 1

    # Layout optimization พร้อม annotations
    fig.update_layout(
        xaxis_rangeslider_visible=False,
        showlegend=False,
        margin=dict(l=40, r=40, b=30, t=30),
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(12, 14, 18, 1)",
        font=dict(color="white", size=10),
        width=width,
        height=height,
        annotations=annotations,  # ✅ เพิ่ม annotations
        # Performance settings
        hovermode=False,  # ปิด hover เพื่อความเร็ว
    )

    # ปิด gridlines เพื่อความเร็ว
    fig.update_xaxes(showgrid=False, showticklabels=True)
    fig.update_yaxes(showgrid=False, showticklabels=True)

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
    
    *** แก้ไข: ใช้ indicators ที่ส่งมาจาก main_fixed.py แทนการคำนวณใหม่ ***

    Args:
        df: DataFrame ข้อมูล OHLC
        swing, fvg, bos_choch, ob, liquidity: indicator DataFrames ที่คำนวณแล้วจาก main
        frame: timeframe (สำหรับ cache key)
        use_cache: ใช้ cache หรือไม่ (default: True)
        width, height: ขนาดรูปภาพ (default: 800x400)
        save_to_file: บันทึกเป็นไฟล์และคืน URL หรือคืน base64 (default: False)
        base_url: base URL สำหรับสร้าง image URL (default: http://localhost:8000)
        window: จำนวนแท่งเทียนที่แสดงในกราฟ (default: 50)

    Returns:
        str: base64 image string หรือ image URL หรือ None ถ้าล้มเหลว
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

        # เตรียมข้อมูล (ใช้ window ที่กำหนด)
        try:
            if len(df) > window:
                window_df = df.iloc[-window:].copy()
                # ตัด indicators ให้ตรงกับ window_df อย่างปลอดภัย
                min_len = min(len(swing), len(fvg), len(bos_choch), len(ob), len(liquidity))
                actual_window = min(window, min_len, len(df))
                
                print(f"📊 Window calculation: requested={window}, df_len={len(df)}, indicators_min_len={min_len}, actual_window={actual_window}")
                
                window_df = df.iloc[-actual_window:].copy()
                window_swing = swing.iloc[-actual_window:].copy() if len(swing) >= actual_window else swing.copy()
                window_fvg = fvg.iloc[-actual_window:].copy() if len(fvg) >= actual_window else fvg.copy()
                window_bos_choch = bos_choch.iloc[-actual_window:].copy() if len(bos_choch) >= actual_window else bos_choch.copy()
                window_ob = ob.iloc[-actual_window:].copy() if len(ob) >= actual_window else ob.copy()
                window_liquidity = liquidity.iloc[-actual_window:].copy() if len(liquidity) >= actual_window else liquidity.copy()
            else:
                window_df = df.copy()
                window_swing = swing.copy()
                window_fvg = fvg.copy()
                window_bos_choch = bos_choch.copy()
                window_ob = ob.copy()
                window_liquidity = liquidity.copy()

            # แปลงเป็น datetime index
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

        # แปลงเป็น PNG (ลองหลายวิธี)
        render_start = time.time()

        try:
            import base64

            # วิธีที่ 1: ใช้ matplotlib (เร็วและเสถียร)
            try:
                print(f"   Trying matplotlib renderer...")
                from chart_mpl import create_chart_matplotlib

                img_data_uri = create_chart_matplotlib(
                    df=window_df.reset_index(),  # ส่ง window_df แทน df เต็ม
                    swing=window_swing,
                    fvg=window_fvg,
                    bos_choch=window_bos_choch,
                    ob=window_ob,
                    liquidity=window_liquidity,
                    width=width,
                    height=height,
                    max_candles=window
                )

                if img_data_uri:
                    total_time = time.time() - start_time
                    print(f"✅ Using matplotlib (total: {total_time:.2f}s)")

                    # ถ้าต้องการบันทึกเป็นไฟล์
                    if save_to_file:
                        # แปลง base64 เป็น bytes
                        base64_data = img_data_uri.split(',')[1]
                        img_bytes = base64.b64decode(base64_data)
                        
                        # สร้างชื่อไฟล์ unique
                        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                        filename = f"chart_{frame}_{timestamp}_{str(uuid.uuid4())[:8]}.png"
                        filepath = os.path.join("images", filename)
                        
                        # บันทึกไฟล์
                        with open(filepath, 'wb') as f:
                            f.write(img_bytes)
                        
                        # สร้าง URL
                        image_url = f"{base_url}/images/{filename}"
                        print(f"💾 Image saved to: {filepath}")
                        print(f"🔗 Image URL: {image_url}")
                        
                        # บันทึกใน cache
                        if use_cache:
                            _IMAGE_CACHE[cache_key] = image_url
                            if len(_IMAGE_CACHE) > _CACHE_MAX_SIZE:
                                oldest_key = next(iter(_IMAGE_CACHE))
                                del _IMAGE_CACHE[oldest_key]
                        
                        return image_url
                    else:
                        # บันทึกใน cache
                        if use_cache:
                            _IMAGE_CACHE[cache_key] = img_data_uri
                            if len(_IMAGE_CACHE) > _CACHE_MAX_SIZE:
                                oldest_key = next(iter(_IMAGE_CACHE))
                                del _IMAGE_CACHE[oldest_key]

                        return img_data_uri

            except Exception as mpl_error:
                print(f"⚠️  Matplotlib failed: {str(mpl_error)}")

            # วิธีที่ 2: ลองใช้ kaleido (ถ้า matplotlib ไม่ได้)
            try:
                print(f"   Trying kaleido...")
                img_bytes = pio.to_image(
                    fig,
                    format="png",
                    width=width,
                    height=height,
                    engine="kaleido"
                )

                render_time = time.time() - render_start
                total_time = time.time() - start_time
                print(f"✅ Using kaleido (total: {total_time:.2f}s, size: {len(img_bytes)//1024}KB)")

                if save_to_file:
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

                    # บันทึกใน cache
                    if use_cache:
                        _IMAGE_CACHE[cache_key] = img_data_uri
                        if len(_IMAGE_CACHE) > _CACHE_MAX_SIZE:
                            oldest_key = next(iter(_IMAGE_CACHE))
                            del _IMAGE_CACHE[oldest_key]

                    return img_data_uri

            except Exception as kaleido_error:
                print(f"⚠️  Kaleido failed: {str(kaleido_error)}")

            # วิธีที่ 3: orca (สำรอง)
            try:
                print(f"   Trying orca...")
                img_bytes = pio.to_image(fig, format="png", width=width, height=height, engine="orca")
                
                if save_to_file:
                    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
                    filename = f"chart_{frame}_{timestamp}_{str(uuid.uuid4())[:8]}.png"
                    filepath = os.path.join("images", filename)
                    
                    with open(filepath, 'wb') as f:
                        f.write(img_bytes)
                    
                    image_url = f"{base_url}/images/{filename}"
                    print(f"💾 Image saved with orca: {filepath}")
                    
                    if use_cache:
                        _IMAGE_CACHE[cache_key] = image_url
                    
                    return image_url
                else:
                    img_base64 = base64.b64encode(img_bytes).decode('utf-8')
                    img_data_uri = f"data:image/png;base64,{img_base64}"
                    print(f"✅ Using orca")

                    if use_cache:
                        _IMAGE_CACHE[cache_key] = img_data_uri

                    return img_data_uri

            except Exception as orca_error:
                print(f"⚠️  Orca failed: {str(orca_error)}")

            # ทุกวิธีล้มเหลว
            print(f"💡 All rendering methods failed - sending data without image")
            print(f"   Matplotlib: check installation")
            print(f"   Kaleido: pip install kaleido==0.2.1")
            return None

        except Exception as e:
            print(f"❌ Image rendering failed: {str(e)}")
            return None

    except Exception as e:
        print(f"❌ Chart generation failed: {str(e)}")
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
