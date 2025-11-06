"""
Fast Chart Generator using Matplotlib (NO KALEIDO)
=================================================
แก้ปัญหา Kaleido ช้าโดยใช้ matplotlib แทน
"""

import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from matplotlib.patches import Rectangle
import pandas as pd
import numpy as np
import base64
import io
from datetime import datetime
import uuid
import os

plt.style.use('dark_background')  # Dark theme

def create_fast_chart_matplotlib(
    window_df: pd.DataFrame,
    fvg_data: pd.DataFrame,
    swing_data: pd.DataFrame,
    bos_choch_data: pd.DataFrame,
    ob_data: pd.DataFrame,
    liquidity_data: pd.DataFrame,
    width: int = 800,
    height: int = 400,
    save_to_file: bool = False,
    base_url: str = "http://localhost:8000",
    frame: str = "1m"
) -> str:
    """
    สร้างกราฟด้วย matplotlib แบบเร็ว (ไม่ใช้ Kaleido)
    """
    try:
        print(f"🚀 Creating matplotlib chart (FAST) - {len(window_df)} candles")
        
        # Debug: แสดงข้อมูล indicators
        print(f"\n📊 DEBUG - Indicator DataFrames Info:")
        print(f"  - swing: {len(swing_data)} rows, columns: {list(swing_data.columns) if len(swing_data) > 0 else 'EMPTY'}")
        print(f"  - fvg: {len(fvg_data)} rows, columns: {list(fvg_data.columns) if len(fvg_data) > 0 else 'EMPTY'}")
        print(f"  - bos_choch: {len(bos_choch_data)} rows, columns: {list(bos_choch_data.columns) if len(bos_choch_data) > 0 else 'EMPTY'}")
        print(f"  - ob: {len(ob_data)} rows, columns: {list(ob_data.columns) if len(ob_data) > 0 else 'EMPTY'}")
        print(f"  - liquidity: {len(liquidity_data)} rows, columns: {list(liquidity_data.columns) if len(liquidity_data) > 0 else 'EMPTY'}")
        
        # Debug: ตรวจสอบค่าที่ไม่ใช่ NaN/0
        if len(ob_data) > 0 and 'OB' in ob_data.columns:
            non_null = ob_data['OB'].notna().sum()
            non_zero = (ob_data['OB'] != 0).sum() if non_null > 0 else 0
            print(f"\n  OB: {non_null} non-null, {non_zero} non-zero")
            if non_zero > 0:
                print(f"    Sample: {ob_data[ob_data['OB'] != 0]['OB'].head(3).tolist()}")
        
        if len(bos_choch_data) > 0:
            if 'BOS' in bos_choch_data.columns:
                non_null = bos_choch_data['BOS'].notna().sum()
                non_zero = (bos_choch_data['BOS'] != 0).sum() if non_null > 0 else 0
                print(f"\n  BOS: {non_null} non-null, {non_zero} non-zero")
            if 'CHOCH' in bos_choch_data.columns:
                non_null = bos_choch_data['CHOCH'].notna().sum()
                non_zero = (bos_choch_data['CHOCH'] != 0).sum() if non_null > 0 else 0
                print(f"  CHOCH: {non_null} non-null, {non_zero} non-zero")
        
        if len(liquidity_data) > 0 and 'Liquidity' in liquidity_data.columns:
            non_null = liquidity_data['Liquidity'].notna().sum()
            non_zero = (liquidity_data['Liquidity'] != 0).sum() if non_null > 0 else 0
            print(f"\n  Liquidity: {non_null} non-null, {non_zero} non-zero")
        
        if len(swing_data) > 0 and 'HighLow' in swing_data.columns:
            non_null = swing_data['HighLow'].notna().sum()
            print(f"\n  Swing HighLow: {non_null} non-null")
            if non_null > 0:
                print(f"    Sample: {swing_data[swing_data['HighLow'].notna()]['HighLow'].head(3).tolist()}")
        print("")  # บรรทัดว่าง
        
        # สร้าง figure
        fig, ax = plt.subplots(figsize=(width/100, height/100), facecolor='#0C0E12')
        ax.set_facecolor('#0C0E12')
        
        # เตรียมข้อมูล
        dates = window_df.index
        opens = window_df['open'].values
        highs = window_df['high'].values
        lows = window_df['low'].values
        closes = window_df['close'].values
        
        # วาดแท่งเทียน (แบบเร็ว)
        for i in range(len(dates)):
            color = '#77dd76' if closes[i] >= opens[i] else '#ff6962'
            
            # เส้นแนวตั้ง (high-low)
            ax.plot([i, i], [lows[i], highs[i]], color=color, linewidth=1)
            
            # ตัวแท่งเทียน
            height = abs(closes[i] - opens[i])
            bottom = min(opens[i], closes[i])
            ax.add_patch(Rectangle((i-0.3, bottom), 0.6, height, 
                                 facecolor=color, edgecolor=color, alpha=0.8))
        
        # วาด FVG (แสดงเฉพาะ active FVG)
        try:
            fvg_count = 0
            fvg_active_count = 0
            if len(fvg_data) > 0 and "FVG" in fvg_data.columns:
                for i in range(len(fvg_data)):
                    if not pd.isna(fvg_data["FVG"].iloc[i]) and fvg_data["FVG"].iloc[i] != 0:
                        top = fvg_data["Top"].iloc[i]
                        bottom = fvg_data["Bottom"].iloc[i]
                        mitigated = fvg_data["MitigatedIndex"].iloc[i] if "MitigatedIndex" in fvg_data.columns else 0
                        
                        fvg_count += 1
                        print(f"  FVG #{fvg_count}: i={i}, top={top}, bottom={bottom}, mitigated={mitigated}")
                        
                        # วาดเฉพาะ active FVG (mitigated == 0)
                        if mitigated == 0:
                            # Active FVG: วาดจาก i ไปถึงท้ายกราฟ
                            ax.add_patch(Rectangle((i, bottom), len(dates)-i, top-bottom,
                                                 facecolor='yellow', alpha=0.25, edgecolor='yellow', linewidth=1))
                            fvg_active_count += 1
                            fvg_active_count += 1
            
            print(f"📊 FVG total: {fvg_count} zones, active: {fvg_active_count}, mitigated: {fvg_count - fvg_active_count}")
        except Exception as fvg_error:
            print(f"⚠️  FVG plotting error: {str(fvg_error)}")
        
        # วาด Order Blocks (แสดงเฉพาะ active OB)
        try:
            ob_count = 0
            ob_active_count = 0
            if len(ob_data) > 0 and "OB" in ob_data.columns:
                for i in range(len(ob_data)):
                    if not pd.isna(ob_data["OB"].iloc[i]) and ob_data["OB"].iloc[i] != 0:
                        top = ob_data["Top"].iloc[i]
                        bottom = ob_data["Bottom"].iloc[i]
                        is_bullish = ob_data["OB"].iloc[i] == 1
                        mitigated = ob_data["MitigatedIndex"].iloc[i] if "MitigatedIndex" in ob_data.columns else 0
                        
                        ob_count += 1
                        print(f"  OB #{ob_count}: i={i}, top={top}, bottom={bottom}, bullish={is_bullish}, mitigated={mitigated}")
                        
                        # วาดเฉพาะ active OB (mitigated == 0)
                        if mitigated == 0:
                            color = 'purple' if is_bullish else 'magenta'
                            ax.add_patch(Rectangle((i, bottom), len(dates)-i, top-bottom,
                                                 facecolor=color, alpha=0.25, edgecolor=color, linewidth=1))
                            ob_active_count += 1
            
            print(f"📊 OB total: {ob_count} blocks, active: {ob_active_count}, mitigated: {ob_count - ob_active_count}")
        except Exception as ob_error:
            print(f"⚠️  OB plotting error: {str(ob_error)}")
        
        # วาด BOS/CHOCH
        try:
            bos_count = 0
            choch_count = 0
            
            if len(bos_choch_data) > 0:
                # BOS
                if "BOS" in bos_choch_data.columns:
                    for i in range(len(bos_choch_data)):
                        if not pd.isna(bos_choch_data["BOS"].iloc[i]) and bos_choch_data["BOS"].iloc[i] != 0:
                            level = bos_choch_data["Level"].iloc[i]
                            broken_idx = int(bos_choch_data["BrokenIndex"].iloc[i]) if "BrokenIndex" in bos_choch_data.columns and not pd.isna(bos_choch_data["BrokenIndex"].iloc[i]) else i
                            is_bullish = bos_choch_data["BOS"].iloc[i] == 1
                            color = 'lime' if is_bullish else 'red'
                            
                            if broken_idx < len(dates):
                                ax.plot([i, broken_idx], [level, level], 
                                       color=color, linewidth=2.5, alpha=0.9, linestyle='-')
                                ax.text(broken_idx, level, 'BOS↑' if is_bullish else 'BOS↓', 
                                       color=color, fontsize=9, ha='left', va='bottom' if is_bullish else 'top',
                                       bbox=dict(boxstyle='round,pad=0.3', facecolor='black', alpha=0.7))
                                bos_count += 1
                
                # CHOCH
                if "CHOCH" in bos_choch_data.columns:
                    for i in range(len(bos_choch_data)):
                        if not pd.isna(bos_choch_data["CHOCH"].iloc[i]) and bos_choch_data["CHOCH"].iloc[i] != 0:
                            level = bos_choch_data["Level"].iloc[i]
                            broken_idx = int(bos_choch_data["BrokenIndex"].iloc[i]) if "BrokenIndex" in bos_choch_data.columns and not pd.isna(bos_choch_data["BrokenIndex"].iloc[i]) else i
                            is_bullish = bos_choch_data["CHOCH"].iloc[i] == 1
                            color = 'orange'
                            
                            if broken_idx < len(dates):
                                ax.plot([i, broken_idx], [level, level], 
                                       color=color, linewidth=2.5, alpha=0.9, linestyle='--')
                                ax.text(broken_idx, level, 'CHoCH↑' if is_bullish else 'CHoCH↓', 
                                       color=color, fontsize=8, ha='left', va='bottom' if is_bullish else 'top',
                                       bbox=dict(boxstyle='round,pad=0.3', facecolor='black', alpha=0.7))
                                choch_count += 1
            
            print(f"📊 BOS drawn: {bos_count}, CHOCH drawn: {choch_count}")
        except Exception as bos_error:
            print(f"⚠️  BOS/CHOCH plotting error: {str(bos_error)}")
        
        # วาด Liquidity
        try:
            liquidity_count = 0
            
            if len(liquidity_data) > 0 and "Liquidity" in liquidity_data.columns:
                for i in range(len(liquidity_data)):
                    if not pd.isna(liquidity_data["Liquidity"].iloc[i]) and liquidity_data["Liquidity"].iloc[i] != 0:
                        level = liquidity_data["Level"].iloc[i]
                        end_idx = int(liquidity_data["End"].iloc[i]) if "End" in liquidity_data.columns and not pd.isna(liquidity_data["End"].iloc[i]) else len(dates)-1
                        swept = liquidity_data["Swept"].iloc[i] if "Swept" in liquidity_data.columns else 0
                        is_high = liquidity_data["Liquidity"].iloc[i] == 1
                        
                        # แยกสี: swept = เทา, active = เหลืองทอง
                        if swept != 0:
                            color = 'gray'
                            alpha = 0.5
                        else:
                            color = 'gold'
                            alpha = 0.9
                        
                        if end_idx < len(dates):
                            ax.plot([i, end_idx], [level, level], 
                                   color=color, linewidth=2.5, alpha=alpha, linestyle='-')
                            ax.text(end_idx, level, 'LIQ↑' if is_high else 'LIQ↓', 
                                   color=color, fontsize=9, ha='left', va='middle',
                                   bbox=dict(boxstyle='round,pad=0.3', facecolor='black', alpha=0.7))
                            liquidity_count += 1
            
            print(f"📊 Liquidity drawn: {liquidity_count} lines")
        except Exception as liq_error:
            print(f"⚠️  Liquidity plotting error: {str(liq_error)}")
        
        # วาด Swing Highs/Lows
        try:
            swing_highs_count = 0
            swing_lows_count = 0
            
            if len(swing_data) > 0 and "HighLow" in swing_data.columns:
                swing_points = []  # เก็บทุก swing point (actual_index, level, type)
                
                # 🔧 FIX: ใช้ iterrows() เพื่อได้ actual DataFrame index แทน sequential index
                for idx, row in swing_data.iterrows():
                    if not pd.isna(row["HighLow"]):
                        level = row["Level"]
                        swing_type = row["HighLow"]
                        swing_points.append((idx, level, swing_type))  # ใช้ idx (actual index) แทน i
                        
                        if swing_type == 1:  # High
                            swing_highs_count += 1
                        elif swing_type == -1:  # Low
                            swing_lows_count += 1
                
                # วาดเส้นเชื่อม swing structure (High->Low->High->Low แบบ zigzag)
                if len(swing_points) > 1:
                    for j in range(len(swing_points) - 1):
                        x1, y1, type1 = swing_points[j]
                        x2, y2, type2 = swing_points[j + 1]
                        
                        # เชื่อมเฉพาะ High->Low หรือ Low->High (ต้องต่างกัน)
                        if type1 != type2:
                            color = 'cyan' if type1 == 1 else 'yellow'  # High->Low = cyan, Low->High = yellow
                            ax.plot([x1, x2], [y1, y2], 
                                   color=color, linewidth=1.5, alpha=0.5, linestyle='--', zorder=3)
                
                # วาดจุด swing
                for actual_idx, level, swing_type in swing_points:
                    if swing_type == 1:  # High
                        ax.scatter([actual_idx], [level], 
                                  color='red', s=120, alpha=0.9, 
                                  marker='v', edgecolors='darkred', linewidths=2,
                                  zorder=5)
                    elif swing_type == -1:  # Low
                        ax.scatter([actual_idx], [level], 
                                  color='lime', s=120, alpha=0.9, 
                                  marker='^', edgecolors='darkgreen', linewidths=2,
                                  zorder=5)
            
            print(f"📊 Swing drawn: {swing_highs_count} highs, {swing_lows_count} lows")
        except Exception as swing_error:
            print(f"⚠️  Swing plotting error: {str(swing_error)}")
        
        # ตั้งค่า axes
        ax.set_xlim(-0.5, len(dates)-0.5)
        ax.set_ylim(lows.min() * 0.999, highs.max() * 1.001)
        
        # ตั้งค่า labels และ colors
        ax.tick_params(colors='white', labelsize=8)
        ax.set_xlabel('Time', color='white', fontsize=10)
        ax.set_ylabel('Price', color='white', fontsize=10)
        
        # ลบ grid
        ax.grid(False)
        
        # จัด layout
        plt.tight_layout()
        
        # บันทึกหรือส่งออก
        if save_to_file:
            # บันทึกเป็นไฟล์
            os.makedirs("images", exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
            filename = f"chart_mpl_{frame}_{timestamp}_{str(uuid.uuid4())[:8]}.png"
            filepath = os.path.join("images", filename)
            
            plt.savefig(filepath, dpi=100, bbox_inches='tight', 
                       facecolor='#0C0E12', edgecolor='none')
            plt.close()
            
            image_url = f"{base_url}/images/{filename}"
            print(f"✅ Matplotlib chart saved: {image_url}")
            return image_url
        else:
            # คืน base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=100, bbox_inches='tight',
                       facecolor='#0C0E12', edgecolor='none')
            buffer.seek(0)
            plt.close()
            
            img_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            return f"data:image/png;base64,{img_base64}"
            
    except Exception as chart_error:
        print(f"❌ Matplotlib chart error: {str(chart_error)}")
        plt.close()
        return None