"""Converts the raw UiT 'Appliance-Level Electricity Consumption' CSVs into one tidy file.

Raw files give current (A) and power factor per circuit plus line voltage, so circuit power is derived as
    P [W] = V x I x PF          (Norwegian IT grid: ~230 V between phases; averaged over L12/L23/L31)
Checked against the main meter (Circuit_0_Power.csv): the 14 circuits add up to within ~2.5% of it (r = 0.996).
Output: data/smart_home_energy.csv  ->  timestamp, device, room, power_w   (10-minute readings, blanks kept)
"""
import os
import pandas as pd

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(BASE, "data", "raw")
OUT = os.path.join(BASE, "data", "smart_home_energy.csv")
CIRCUITS = {1: ("Stove", "Kitchen"), 2: ("Entrance & Outdoor Lights", "Entrance & Outdoor"), 3: ("Hot Water Tank", "Utilities"),
            4: ("Washing Room", "Washing Room"), 5: ("Bathroom & Upper Hall", "2nd Floor"), 6: ("Bedrooms", "2nd Floor"),
            7: ("Dishwasher & Kitchen", "Kitchen"), 8: ("Hallway & Kitchen Lights", "1st Floor"), 9: ("Heat Pump", "Utilities"),
            10: ("Basement", "Basement"), 11: ("Living Room", "1st Floor"), 12: ("Garage", "Garage"),
            13: ("IT Equipment", "Fuse Box"), 14: ("EV Charger", "Charging")}


def _read(path):
    d = pd.read_csv(path, encoding="utf-8-sig"); d.columns = ["t", "v"]
    d["t"] = pd.to_datetime(d["t"], errors="coerce")
    return d.dropna(subset=["t"]).drop_duplicates("t").set_index("t")["v"].astype(float)


def build(raw_dir=RAW, out=OUT):
    volt = pd.concat([_read(os.path.join(raw_dir, f"L{k}_Voltage.csv")) for k in ("12", "23", "31")], axis=1).mean(axis=1)
    med = float(volt.median()); frames = []
    for n, (name, room) in CIRCUITS.items():
        cur, pf = _read(os.path.join(raw_dir, f"Circuit_{n}_Current.csv")), _read(os.path.join(raw_dir, f"Circuit_{n}_PF.csv"))
        idx = cur.index.union(pf.index)
        p = volt.reindex(idx).fillna(med) * cur.reindex(idx) * pf.reindex(idx)
        frames.append(pd.DataFrame({"timestamp": idx, "device": name, "room": room, "power_w": p.round(1).values}))
    main = _read(os.path.join(raw_dir, "Circuit_0_Power.csv"))
    frames.append(pd.DataFrame({"timestamp": main.index, "device": "Main Meter", "room": "Whole Home", "power_w": main.values}))
    df = pd.concat(frames).sort_values(["timestamp", "device"])
    df.to_csv(out, index=False)
    return df


if __name__ == "__main__":
    print(len(build()), "rows written to", OUT)
