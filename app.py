import streamlit as st
import pandas as pd
import requests
import pydeck as pdk
import time
import math
from datetime import datetime

st.set_page_config(page_title="MRC Smart Radar", layout="wide")

# ၁။ တည်နေရာ သတ်မှတ်ချက် (စစ်တွေအတွက် ပြင်ဆင်ထားသည်)
HOME_LAT = 20.14  
HOME_LON = 92.90
ALERT_RADIUS_KM = 1000

# ၂။ သင်္ချာဆိုင်ရာ Function များ
def calculate_distance(lat1, lon1, lat2, lon2):
    R = 6371
    dlat, dlon = math.radians(lat2-lat1), math.radians(lon2-lon1)
    a = math.sin(dlat/2)**2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon/2)**2
    return R * 2 * math.atan2(math.sqrt(a), math.sqrt(1-a))

def is_heading_towards(p_lat, p_lon, p_track, home_lat, home_lon):
    if p_track is None: return False
    y = math.sin(math.radians(home_lon - p_lon)) * math.cos(math.radians(home_lat))
    x = math.cos(math.radians(p_lat)) * math.sin(math.radians(home_lat)) - \
        math.sin(math.radians(p_lat)) * math.cos(math.radians(home_lat)) * math.cos(math.radians(home_lon - p_lon))
    bearing_to_home = (math.degrees(math.atan2(y, x)) + 360) % 360
    diff = abs(p_track - bearing_to_home)
    if diff > 180: diff = 360 - diff
    return diff <= 20  

def trigger_alarm():
    siren_url = "https://actions.google.com/sounds/v1/emergency/ambulance_siren.ogg"
    st.components.v1.html(f"""<audio autoplay loop><source src="{siren_url}"></audio>""", height=0)

st.title("🛡️ MRC Smart Radar (စစ်တွေမြို့)")

# ၃။ ဒေတာဆွဲယူခြင်း
def get_data():
    url = "https://opensky-network.org/api/states/all"
    bounds = {'lamin': 18.0, 'lamax': 22.0, 'lomin': 91.0, 'lomax': 94.5}
    try:
        r = requests.get(url, params=bounds, timeout=10)
        states = r.json().get('states', [])
        return pd.DataFrame(states, columns=['icao24', 'callsign', 'origin', 'time_pos', 'last_con', 'lon', 'lat', 'alt', 'onground', 'vel', 'track', 'ver_rate', 'sensors', 'geo_alt', 'squawk', 'spi', 'pos_src']) if states else pd.DataFrame()
    except: return pd.DataFrame()

df = get_data()

# --- မြေပုံအတွက် Layers များ စတင်ပြင်ဆင်ခြင်း ---
map_layers = []

# မိမိတည်နေရာကို အပြာရောင်အစက်ဖြင့် အမြဲပြထားမည်
home_marker = pd.DataFrame({'lon': [HOME_LON], 'lat': [HOME_LAT]})
map_layers.append(pdk.Layer(
    "ScatterplotLayer",
    data=home_marker,
    get_position='[lon, lat]',
    get_color='[0, 128, 255]',
    get_radius=3000,
))

# ၄။ လေယာဉ်ရှိလျှင် လုပ်ဆောင်မည့် Logic
if not df.empty:
    df['callsign'] = df['callsign'].str.strip()
    df['dist'] = df.apply(lambda r: calculate_distance(HOME_LAT, HOME_LON, r['lat'], r['lon']), axis=1)
    df['heading_home'] = df.apply(lambda r: is_heading_towards(r['lat'], r['lon'], r['track'], HOME_LAT, HOME_LON), axis=1)
    
    danger_df = df[(df['dist'] <= ALERT_RADIUS_KM) & (df['heading_home'] == True)]
    
    if not danger_df.empty:
        st.markdown(f"""<div style="background-color:#8B0000; padding:20px; border-radius:15px; text-align:center; border: 5px solid yellow;">
            <h1 style="color:white; margin:0;">🚨 သတိပြုရန်! လေယာဉ် စစ်တွေသို့ တည့်တည့်လာနီပါရေ! 🚨</h1>
            <p style="color:yellow; font-size:20px;">အကွာအဝေး: {round(danger_df.iloc[0]['dist'], 2)} km</p>
            </div>""", unsafe_allow_html=True)
        trigger_alarm()
    else:
        near_df = df[df['dist'] <= ALERT_RADIUS_KM]
        if not near_df.empty:
            st.info(f"ℹ️ လေယာဉ် {len(near_df)} စီး အနားမှာရှိကေလေ့ မြို့သို့ ဦးတည်မနီပါ။")
        else:
            st.success("✅ လက်ဟိတွင် အန္တရာယ်ဟိရေ လေယာဉ် မတွိ့သိမ့်ပါ။")

    # လေယာဉ်များအတွက် Layer ထည့်ခြင်း
    df['color'] = df.apply(lambda r: [255, 0, 0] if r['heading_home'] and r['dist'] <= ALERT_RADIUS_KM else [255, 255, 0], axis=1)
    map_layers.append(pdk.Layer(
        "ScatterplotLayer",
        data=df,
        get_position='[lon, lat]',
        get_color='color',
        get_radius=5000,
    ))
    
    st.write("📋 လေယာဉ်အသေးစိတ်စာရင်း:")
    st.dataframe(df[['callsign', 'dist', 'heading_home', 'vel']].sort_values('dist'))
else:
    st.info("📡 Radar စောင့်ကြည့်နီပါရေ... လက်ရှိတွင် လေယာဉ်မရှိသေးပါ။")

# ၅။ မြေပုံပြသခြင်း (လေယာဉ်ရှိရှိ မရှိရှိ ဤနေရာတွင် အမြဲ Run ပါသည်)
view = pdk.ViewState(latitude=HOME_LAT, longitude=HOME_LON, zoom=7.5)
st.pydeck_chart(pdk.Deck(layers=map_layers, initial_view_state=view))

# ၆။ Refresh
st.caption(f"နောက်ဆုံးစစ်ဆေးချိန်: {datetime.now().strftime('%H:%M:%S')}")
time.sleep(30)
st.rerun()