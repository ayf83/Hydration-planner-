import streamlit as st
import math
import pandas as pd

st.set_page_config(page_title="Run Fuel & Hydration Planner", page_icon="🏃‍♂️", layout="centered")

# -------------------- Helpers --------------------

def h_m_to_hours(hours:int, minutes:int)->float:
    return max(0.0, hours) + max(0.0, minutes)/60.0

def clamp(x, lo, hi):
    return max(lo, min(hi, x))

def estimate_sweat_rate_L_per_h(temp_c: float, humidity: float, intensity: str) -> float:
    """Simple heuristic model.
    Baseline at 20°C & 40% RH by intensity.
    Then adjust for temperature and humidity. Capped 0.4–2.5 L/h.
    """
    baseline = {
        "Easy / Recovery": 0.6,
        "Long steady": 0.9,
        "Tempo / Marathon pace": 1.0,
        "Intervals / Hard": 1.2,
        "Trail / Hilly": 0.9,
    }.get(intensity, 0.9)

    # Temperature adjustment (per °C from 20°C)
    temp_adj = 0.04 * (temp_c - 20.0)  # +40 ml/h per °C above 20
    # Humidity adjustment
    hum_adj = 0.0
    if humidity >= 80:
        hum_adj = 0.20
    elif humidity >= 60:
        hum_adj = 0.10
    elif humidity <= 30:
        hum_adj = -0.10

    rate = baseline + temp_adj + hum_adj
    return clamp(rate, 0.4, 2.5)

def carbs_guideline(intensity: str):
    # g per hour recommended ranges
    guide = {
        "Easy / Recovery": (30, 45),
        "Long steady": (45, 60),
        "Tempo / Marathon pace": (60, 75),
        "Intervals / Hard": (60, 90),
        "Trail / Hilly": (45, 75),
    }
    return guide.get(intensity, (45, 60))

def pick_ph_combo_per_500ml(target_per_500: float):
    """Pick the closest PH sachet/tablet strength per 500 ml to hit target sodium.
    Options per 500 ml: 0, 250 (PH500), 330 (Phizz), 500 (PH1000), 750 (PH1500).
    We'll prefer PH options; Phizz appears as 'optional add' when it's the closest.
    """
    options = [
        ("Water only", 0),
        ("PH 500", 250),
        ("Phizz 3-in-1", 330),
        ("PH 1000", 500),
        ("PH 1500", 750),
    ]
    best = min(options, key=lambda x: abs(x[1] - target_per_500))
    return best

def make_mix_plan(fluid_L_per_h: float, sodium_target_mg_per_h: float):
    """Suggest what to put in each 500 ml based on target/h and fluid rate."""
    half_l_units = max(1, round(fluid_L_per_h / 0.5))  # how many 500 ml units per hour
    per_500_needed = sodium_target_mg_per_h / half_l_units
    choice_name, choice_mg = pick_ph_combo_per_500ml(per_500_needed)
    achieved_per_h = choice_mg * half_l_units
    return {
        "500 ml units/hour": half_l_units,
        "Suggested mix": choice_name,
        "Sodium per 500 ml (mg)": choice_mg,
        "Estimated sodium from drink (mg/h)": achieved_per_h,
        "Gap vs target (mg/h)": round(achieved_per_h - sodium_target_mg_per_h, 0),
    }

# -------------------- UI --------------------

st.title("🏃‍♂️ Run Fuel & Hydration Planner")
st.caption("Personalized using your sweat sodium concentration. This is a v1 heuristic tool; adjust based on feel and experience.")

colA, colB = st.columns(2)
with colA:
    run_type = st.selectbox(
        "Run type",
        ["Easy / Recovery", "Long steady", "Tempo / Marathon pace", "Intervals / Hard", "Trail / Hilly"],
        index=1
    )
with colB:
    hours = st.number_input("Duration hours", min_value=0, max_value=12, value=2, step=1)
    minutes = st.number_input("Duration minutes", min_value=0, max_value=59, value=15, step=5)

col1, col2, col3 = st.columns(3)
with col1:
    temp_c = st.number_input("Air temperature (°C)", value=35.0, step=0.5)
with col2:
    humidity = st.number_input("Humidity (%)", value=60.0, step=1.0)
with col3:
    wind = st.number_input("Wind speed (m/s) (optional)", value=0.0, step=0.5)

st.divider()

col4, col5, col6 = st.columns(3)
with col4:
    sweat_sodium = st.number_input("Your sweat sodium concentration (mg/L)", value=860, step=10)
with col5:
    know_rate = st.checkbox("I know my sweat rate (L/h)")
    rate_input = 1.0
    if know_rate:
        rate_input = st.number_input("Enter your sweat rate (L/h)", value=1.0, min_value=0.4, max_value=2.5, step=0.1)
with col6:
    replace_pct = st.slider("Replacement target (% of sodium lost)", min_value=50, max_value=100, value=70, step=5)

st.divider()

duration_h = h_m_to_hours(int(hours), int(minutes))
if know_rate:
    sweat_rate = rate_input
else:
    sweat_rate = estimate_sweat_rate_L_per_h(temp_c, humidity, run_type)

sodium_loss_mg_per_h = sweat_rate * sweat_sodium
sodium_target_mg_per_h = sodium_loss_mg_per_h * (replace_pct/100.0)

fluid_target_L_per_h = sweat_rate  # Replace fluids roughly at sweat rate (adjust by feel)
total_fluid_L = fluid_target_L_per_h * duration_h
total_sodium_target_mg = sodium_target_mg_per_h * duration_h

carb_min, carb_max = carbs_guideline(run_type)
carb_target_g_per_h = st.slider("Carb target (g/h)", min_value=20, max_value=100, value=int((carb_min+carb_max)//2), step=5)
total_carb_g = carb_target_g_per_h * duration_h

mix_plan = make_mix_plan(fluid_target_L_per_h, sodium_target_mg_per_h)

st.subheader("📊 Per-hour targets")
col7, col8, col9 = st.columns(3)
with col7:
    st.metric("Fluid (L/h)", f"{fluid_target_L_per_h:.2f}")
with col8:
    st.metric("Sodium (mg/h)", f"{sodium_target_mg_per_h:.0f}", help=f"Estimated loss {sodium_loss_mg_per_h:.0f} mg/h × {replace_pct}%")
with col9:
    st.metric("Carbs (g/h)", f"{carb_target_g_per_h:.0f}", help=f"Guideline for {run_type}: {carb_min}-{carb_max} g/h")

st.subheader("🔢 Totals for the whole run")
col10, col11, col12 = st.columns(3)
with col10:
    st.metric("Total Fluid (L)", f"{total_fluid_L:.2f}")
with col11:
    st.metric("Total Sodium (mg)", f"{total_sodium_target_mg:.0f}")
with col12:
    st.metric("Total Carbs (g)", f"{total_carb_g:.0f}")

st.subheader("🥤 Mixing suggestion (drinks)")
st.write("Based on standard **500 ml** bottle units. Adjust by taste and gut comfort.")
mix_df = pd.DataFrame({
    "500 ml units/hour": [mix_plan["500 ml units/hour"]],
    "Suggested mix": [mix_plan["Suggested mix"]],
    "Sodium per 500 ml (mg)": [mix_plan["Sodium per 500 ml (mg)"]],
    "Estimated sodium from drink (mg/h)": [mix_plan["Estimated sodium from drink (mg/h)"]],
    "Gap vs target (mg/h)": [mix_plan["Gap vs target (mg/h)"]],
})
st.dataframe(mix_df, use_container_width=True)

st.caption("""
Notes:
- Options assume per 500 ml: **PH 1500 = 750 mg**, **PH 1000 = 500 mg**, **PH 500 = 250 mg**, **Phizz = 330 mg**.
- If your sodium target is higher than the drink can reasonably provide, consider **salty foods** or **electrolyte capsules** to top up.
- Matching **fluids to thirst** is fine if it keeps gut happy; in long/hot sessions aim to stay within ~2% bodyweight of starting mass.
- This planner is a heuristic starting point—tweak based on your data (body mass change, urine color, how you felt, etc.).
""")

st.divider()
st.subheader("🧪 What to tweak after a test run")
st.write("""
- **Finished significantly lighter (>2% BW loss)** → raise **fluid L/h** a bit.
- **Urinated frequently / sloshy stomach** → lower **fluid L/h** slightly or spread sips.
- **Cramping / headache / woozy** with clear urine → increase **sodium mg/h**.
- **GI distress** → spread carbs across gels/chews/drink, and avoid big boluses.
""")
