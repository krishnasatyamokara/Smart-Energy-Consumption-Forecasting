"""Data pipeline, models (Linear Regression + LSTM), analytics and suggestions."""
import os, io, json, time, random
import numpy as np, pandas as pd, joblib
from sklearn.linear_model import LinearRegression
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

os.environ.setdefault("TF_CPP_MIN_LOG_LEVEL", "2")
try:
    from tensorflow import keras
    HAS_TF = True
except Exception:
    keras, HAS_TF = None, False

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_PATH = os.path.join(BASE, "data", "smart_home_energy.csv")
MODEL_DIR = os.path.join(BASE, "models")
WINDOW, TARIFF, CO2 = 24, 7.5, 0.82          # hours, Rs/kWh, kg CO2/kWh
BASE_F = ["hour_sin", "hour_cos", "weekend", "lag_1", "lag_2", "lag_3", "lag_24", "roll_24"]
WEEKLY_F = ["lag_168", "roll_168"]      # only used when there are >= 60 days of data (they cost 7 days of training rows)


def feats_for(n_hours): return BASE_F + (WEEKLY_F if n_hours >= 24 * 60 else [])
S = {}                                       # in-memory state


# ───────────── Modules 1-2: collection, cleaning, preprocessing ─────────────
MAIN = "Main Meter"


def load_clean():
    if not os.path.exists(DATA_PATH):
        from ml.ingest_raw import build
        build()
    df = pd.read_csv(DATA_PATH)
    df.columns = [c.strip().lower() for c in df.columns]
    df = df.rename(columns={"time": "timestamp", "datetime": "timestamp", "date": "timestamp", "appliance": "device",
                            "power": "power_w", "watts": "power_w", "power_kw": "energy_kwh", "energy": "energy_kwh", "kwh": "energy_kwh"})
    if "room" not in df: df["room"] = "Home"
    has_power = "power_w" in df
    val = "power_w" if has_power else "energy_kwh"
    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df[val] = pd.to_numeric(df[val], errors="coerce")
    rows = len(df)
    df = df.dropna(subset=["timestamp", "device"])
    dups = int(df.duplicated(["timestamp", "device"]).sum())
    df = df.drop_duplicates(["timestamp", "device"])
    rooms = df.groupby("device")["room"].first().to_dict(); rooms["Other (unmetered)"] = "Whole Home"
    wide = df.pivot(index="timestamp", columns="device", values=val)            # keeps blanks as NaN
    before = len(wide); wide = wide.dropna(how="all")                           # drop total outages (no sensor reported)
    step = wide.index.to_series().diff().mode().iloc[0]
    wide = wide.reindex(pd.date_range(wide.index.min(), wide.index.max(), freq=step))   # explicit missing timestamps
    miss = wide.isna()
    wide = wide.interpolate(limit=max(int(pd.Timedelta(hours=1) / step), 1), limit_area="inside")   # short gaps: interpolate
    wide = wide.fillna(wide.groupby(wide.index.hour).transform("median")).fillna(0)   # long gaps: typical value for that hour
    if MAIN in wide:                                                            # what the circuits do not explain
        circ = [c for c in wide.columns if c != MAIN]
        wide["Other (unmetered)"] = (wide[MAIN] - wide[circ].sum(axis=1)).clip(lower=0)
        wide = wide.drop(columns=MAIN)
    wide = wide.clip(lower=0, upper=wide.quantile(0.999), axis=1)               # spikes
    q = {"rows": rows, "duplicates": dups, "outage_steps_dropped": int(before - len(miss)),
         "imputed_pct": round(float(miss.mean().mean() * 100), 1)}
    raw10 = wide.copy()
    if has_power:                                                               # W every 10 min -> kWh per hour (full hours only)
        full = wide.iloc[:, 0].resample("h").count(); full = full[full >= max(int(pd.Timedelta(hours=1) / step), 1)].index
        hourly = (wide.resample("h").mean().loc[full] / 1000.0)
    else:
        hourly = wide.resample("h").sum()
    return rooms, hourly, raw10, q


def data():
    if "wide" not in S:
        rooms, wide, raw10, q = load_clean()
        S.update(rooms=rooms, wide=wide, total=wide.sum(axis=1), raw10=raw10, quality=q)
    return S


# ───────────── Module 3: feature engineering ─────────────
def make_features(total):
    f = pd.DataFrame({"y": total}); i = f.index
    f["hour_sin"], f["hour_cos"] = np.sin(2 * np.pi * i.hour / 24), np.cos(2 * np.pi * i.hour / 24)
    f["weekend"] = (i.dayofweek >= 5).astype(float)
    for l in (1, 2, 3, 24, 168): f[f"lag_{l}"] = f.y.shift(l)
    f["roll_24"] = f.y.shift(1).rolling(24).mean()
    f["roll_168"] = f.y.shift(1).rolling(168).mean()
    return f[["y"] + feats_for(len(total))].dropna()


def feat_row(h, ts):
    a = np.asarray(h[-168:])
    row = {"hour_sin": np.sin(2 * np.pi * ts.hour / 24), "hour_cos": np.cos(2 * np.pi * ts.hour / 24), "weekend": float(ts.dayofweek >= 5),
           "lag_1": a[-1], "lag_2": a[-2], "lag_3": a[-3], "lag_24": a[-24], "roll_24": a[-24:].mean(), "lag_168": a[0], "roll_168": a.mean()}
    cols = feats_for(len(data()["total"]))
    return pd.DataFrame([[row[c] for c in cols]], columns=cols)


def seq_feats(total):
    i = total.index
    return np.column_stack([total.values, np.sin(2 * np.pi * i.hour / 24), np.cos(2 * np.pi * i.hour / 24),
                            (i.dayofweek >= 5).astype(float)])


def metrics(y, p):
    y, p = np.asarray(y), np.asarray(p)
    return {"MAE": round(float(mean_absolute_error(y, p)), 4), "RMSE": round(float(np.sqrt(mean_squared_error(y, p))), 4),
            "R2": round(float(r2_score(y, p)), 4), "Accuracy": round(float(100 * (1 - np.abs(y - p).sum() / y.sum())), 2)}


# ───────────── Modules 4-6: baseline, LSTM, tuning, evaluation ─────────────
def build_lstm(units, lr):
    m = keras.Sequential([keras.layers.Input((WINDOW, 4)), keras.layers.LSTM(units), keras.layers.Dropout(0.2),
                          keras.layers.Dense(32, activation="relu"), keras.layers.Dense(1)])
    m.compile(optimizer=keras.optimizers.Adam(lr), loss="mse")
    return m


def fit_seq(Xtr, ytr, Xva, yva, units, lr, batch, epochs):
    if HAS_TF:
        keras.utils.set_random_seed(7)
        m = build_lstm(units, lr)
        h = m.fit(Xtr, ytr, validation_data=(Xva, yva), epochs=epochs, batch_size=batch, verbose=0,
                  callbacks=[keras.callbacks.EarlyStopping(patience=6, restore_best_weights=True)])
        return m, float(min(h.history["val_loss"])), h.history["loss"], h.history["val_loss"]
    from sklearn.neural_network import MLPRegressor
    m = MLPRegressor(hidden_layer_sizes=(units, 32), learning_rate_init=lr, batch_size=batch, max_iter=epochs * 5, random_state=7)
    m.fit(Xtr.reshape(len(Xtr), -1), ytr)
    val = float(np.mean((m.predict(Xva.reshape(len(Xva), -1)) - yva) ** 2))
    return m, val, [float(x) for x in m.loss_curve_], []


def seq_predict(m, X):
    if HAS_TF and isinstance(m, keras.Model): return m.predict(X, verbose=0).ravel()
    return m.predict(X.reshape(len(X), -1))


def train_all(tune=False, epochs=40, log=print):
    os.makedirs(MODEL_DIR, exist_ok=True)
    total = data()["total"]; m = len(total)
    ntr, nva = int(.7 * m), int(.85 * m)                    # chronological 70/15/15 split
    t_tr_end, t_va_end = total.index[ntr - 1], total.index[nva - 1]

    # baseline: Linear Regression
    f = make_features(total); fe = feats_for(m)
    tr, te = f.loc[:t_tr_end], f.loc[t_va_end + pd.Timedelta(hours=1):]
    va = f.loc[t_tr_end + pd.Timedelta(hours=1):t_va_end]
    lr = LinearRegression().fit(tr[fe], tr.y)
    p_lr = np.clip(lr.predict(te[fe]), 0, None)
    lr_val_rmse = float(np.sqrt(np.mean((np.clip(lr.predict(va[fe]), 0, None) - va.y.values) ** 2)))
    joblib.dump(lr, os.path.join(MODEL_DIR, "linear_regression.joblib"))
    log("Linear Regression:", metrics(te.y, p_lr))

    # sequence model
    feats = seq_feats(total)
    scaler = MinMaxScaler().fit(feats[:ntr, [0]])
    Z = feats.copy(); Z[:, 0] = scaler.transform(feats[:, [0]])[:, 0]
    X = np.stack([Z[i:i + WINDOW] for i in range(m - WINDOW)]); y = Z[WINDOW:, 0]
    a, b = ntr - WINDOW, nva - WINDOW
    Xtr, ytr, Xva, yva, Xte, yte = X[:a], y[:a], X[a:b], y[a:b], X[b:], y[b:]
    grid = [(u, l, bs) for u in (16, 32, 64) for l in (1e-3, 3e-3) for bs in (16, 32)] if tune else [(64, 3e-3, 16)]
    tuning, best = [], None
    for u, l, bs in grid:
        mod, val, hl, hv = fit_seq(Xtr, ytr, Xva, yva, u, l, bs, epochs)
        tuning.append({"units": u, "lr": l, "batch": bs, "val_loss": round(val, 5)})
        log("tried", tuning[-1])
        if best is None or val < best[1]: best = (mod, val, hl, hv, {"units": u, "lr": l, "batch": bs, "epochs": epochs})
    mod, _, hl, hv, params = best
    ls_val = np.clip(scaler.inverse_transform(seq_predict(mod, Xva).reshape(-1, 1)).ravel(), 0, None)
    ls_val_rmse = float(np.sqrt(np.mean((ls_val - scaler.inverse_transform(yva.reshape(-1, 1)).ravel()) ** 2)))
    p_ls = np.clip(scaler.inverse_transform(seq_predict(mod, Xte).reshape(-1, 1)).ravel(), 0, None)
    y_true = scaler.inverse_transform(yte.reshape(-1, 1)).ravel()
    joblib.dump(scaler, os.path.join(MODEL_DIR, "scaler.joblib"))
    if HAS_TF: mod.save(os.path.join(MODEL_DIR, "lstm.keras"))
    else: joblib.dump(mod, os.path.join(MODEL_DIR, "mlp.joblib"))
    ts_te = total.index[WINDOW:][b:]
    # align baseline predictions to the same test timestamps
    p_lr_al = pd.Series(p_lr, index=te.index).reindex(ts_te).ffill().bfill().values
    res = {"trained_at": time.strftime("%Y-%m-%d %H:%M"), "deep_model": "LSTM" if HAS_TF else "MLP (LSTM fallback)",
           "metrics": {"Linear Regression": metrics(y_true, p_lr_al), deep_name(): metrics(y_true, p_ls)},
           "best_params": params, "tuning": tuning, "history": {"loss": [round(v, 5) for v in hl], "val_loss": [round(v, 5) for v in hv]},
           "test": {"ts": [t.strftime("%d %b %H:00") for t in ts_te[-168:]], "actual": np.round(y_true[-168:], 3).tolist(),
                    "lr": np.round(p_lr_al[-168:], 3).tolist(), "lstm": np.round(p_ls[-168:], 3).tolist()}}
    res["val_rmse"] = {"Linear Regression": round(lr_val_rmse, 4), deep_name(): round(ls_val_rmse, 4)}
    res["best_model"] = min(res["val_rmse"], key=res["val_rmse"].get)         # chosen on validation, reported on test
    res["split_hours"] = {"train": ntr, "validation": nva - ntr, "test": m - nva}
    json.dump(res, open(os.path.join(MODEL_DIR, "results.json"), "w"))
    log("Deep model:", res["metrics"][deep_name()])
    return res


def deep_name(): return "LSTM" if HAS_TF else "MLP (LSTM fallback)"


def ensure_models():
    need = ["linear_regression.joblib", "scaler.joblib", "results.json", "lstm.keras" if HAS_TF else "mlp.joblib"]
    if not all(os.path.exists(os.path.join(MODEL_DIR, n)) for n in need):
        print("Training models (first run)…"); train_all()
    S["lr"] = joblib.load(os.path.join(MODEL_DIR, "linear_regression.joblib"))
    S["scaler"] = joblib.load(os.path.join(MODEL_DIR, "scaler.joblib"))
    S["seq"] = keras.models.load_model(os.path.join(MODEL_DIR, "lstm.keras")) if HAS_TF else joblib.load(os.path.join(MODEL_DIR, "mlp.joblib"))
    S["results"] = json.load(open(os.path.join(MODEL_DIR, "results.json")))
    data()


# ───────────── Forecasting ─────────────
def _seq_step(hist, times):
    idx = pd.DatetimeIndex(times[-WINDOW:])
    w = np.column_stack([S["scaler"].transform(np.array(hist[-WINDOW:]).reshape(-1, 1))[:, 0], np.sin(2 * np.pi * idx.hour / 24),
                         np.cos(2 * np.pi * idx.hour / 24), (idx.dayofweek >= 5).astype(float)])
    p = float(seq_predict(S["seq"], w[None])[0])
    return max(float(S["scaler"].inverse_transform([[p]])[0][0]), 0)


def forecast(hours=24):
    total = data()["total"]; last = total.index[-1]
    hl, hs = list(total.values[-168:]), list(total.values[-WINDOW:]); ts = list(total.index[-WINDOW:])
    out_lr, out_ls, labels = [], [], []
    for k in range(hours):
        t = last + pd.Timedelta(hours=k + 1)
        v = max(float(S["lr"].predict(feat_row(hl, t))[0]), 0); hl.append(v); out_lr.append(v)
        s = _seq_step(hs, ts); hs.append(s); ts.append(t); out_ls.append(s)
        labels.append(t.strftime("%d %b %H:00"))
    hist = total[-48:]
    r = lambda a: [round(x, 3) for x in a]
    best = out_ls if S["results"]["best_model"] != "Linear Regression" else out_lr
    return {"labels": labels, "lr": r(out_lr), "lstm": r(out_ls), "deep_name": deep_name(),
            "history": {"labels": [t.strftime("%d %b %H:00") for t in hist.index], "values": r(hist.values)},
            "total_kwh": round(sum(best), 1), "cost": round(sum(best) * TARIFF), "peak_label": labels[int(np.argmax(best))],
            "peak_kwh": round(max(best), 2)}


def predict_single(recent, hour, weekend):
    h = [recent] * 168
    base = pd.Timestamp("2024-01-06" if weekend else "2024-01-08") + pd.Timedelta(hours=hour)
    lr = max(float(S["lr"].predict(feat_row(h, base))[0]), 0)
    times = list(pd.date_range(end=base - pd.Timedelta(hours=1), periods=WINDOW, freq="h"))
    return {"lr": round(lr, 3), "lstm": round(_seq_step([recent] * WINDOW, times), 3)}


# ───────────── Analytics for the dashboard ─────────────
def _win():
    n = len(data()["total"]); return max(min(720, (n // 2 // 24) * 24), min(24, n))


def summary():
    d = data(); t, w = d["total"], d["wide"]; W = _win(); days = max(W // 24, 1)
    last, prev = t[-W:], t[-2 * W:-W]
    dev = w[-W:].sum().sort_values(ascending=False); hr = t.groupby(t.index.hour).mean()
    chg = round(float(100 * (last.sum() - prev.sum()) / prev.sum()), 1) if len(prev) == W and prev.sum() > 0 else None
    q = d["quality"]
    return {"total_kwh": round(float(last.sum()), 1), "cost": round(float(last.sum() * TARIFF)), "avg_daily": round(float(last.sum() / days), 2),
            "change_pct": chg, "peak_hour": int(hr.idxmax()), "top_device": dev.index[0], "top_share": round(float(100 * dev.iloc[0] / dev.sum()), 1),
            "co2": round(float(last.sum() * CO2)), "days": days, "records": q["rows"], "circuits": len(w.columns), "imputed_pct": q["imputed_pct"],
            "span": f"{t.index[0]:%d %b %Y} – {t.index[-1]:%d %b %Y}"}


def consumption(period, device="all"):
    d = data(); s = d["total"] if device == "all" else d["wide"][device]
    if period == "hourly":
        r, fmt, part = s[-48:], "%d %b %H:00", np.zeros(len(s[-48:]), bool)
    else:
        rule, fmt = {"weekly": ("W", "Wk to %d %b"), "monthly": ("MS", "%b %Y")}.get(period, ("D", "%d %b"))
        r, c = s.resample(rule).sum(), s.resample(rule).count()
        exp = {"D": 24, "W": 168}.get(rule, None); exp = r.index.days_in_month.values * 24 if exp is None else exp
        part = c.values < 0.95 * exp
        if rule == "D": r, part = r[-30:], part[-30:]
    full = r[~part] if (~part).any() else r
    return {"labels": [t.strftime(fmt) for t in r.index], "values": [round(float(v), 3) for v in r.values], "partial": [bool(p) for p in part],
            "avg": round(float(full.mean()), 2), "peak": round(float(full.max()), 2), "peak_label": full.idxmax().strftime(fmt), "total": round(float(r.sum()), 1)}


def heatmap():
    t = data()["total"]; g = t.groupby([t.index.dayofweek, t.index.hour]).mean().unstack()
    return {"days": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], "values": g.round(3).values.tolist()}


def devices(days=None):
    d = data(); days = days or max(_win() // 24, 1); w = d["wide"][-24 * days:]; tot = w.sum().sort_values(ascending=False)
    prof = w.groupby(w.index.hour).mean()
    return {"items": [{"device": k, "room": d["rooms"].get(k, "Home"), "kwh": round(float(v), 1), "share": round(float(100 * v / tot.sum()), 1),
                       "cost": round(float(v * TARIFF))} for k, v in tot.items()],
            "profile": {k: prof[k].round(3).tolist() for k in tot.index}, "hours": list(range(24)), "days": days}


def suggestions():
    d = data(); hrs = _win(); w = d["wide"][-hrs:]; kwh = w.sum(); tot = float(kwh.sum()); scale = 720 / hrs; out = []
    h = w.index.hour
    part = lambda dev, hs: 100 * float(w[dev][h.isin(hs)].sum() / max(w[dev].sum(), 1e-9))
    share = lambda dev: 100 * float(kwh[dev]) / tot
    EVE, NIGHT = [17, 18, 19, 20, 21], [23, 0, 1, 2, 3, 4, 5, 6]
    R = {  # device: (icon, title, text, fraction saved, tag)
     "Heat Pump": ("♨", "Lower the heat pump setpoint by 1–2 °C", lambda: f"The heat pump takes {share('Heat Pump'):.0f}% of your electricity. Each degree lower trims its use by roughly 5%, and a night setback saves more.", .10, "High impact"),
     "Hot Water Tank": ("◍", "Keep the hot water tank at 60 °C and put it on a timer", lambda: f"The tank is {share('Hot Water Tank'):.0f}% of usage, with {part('Hot Water Tank', EVE):.0f}% of it in the evening peak. Insulating the pipes cuts standby loss.", .08, "Quick win"),
     "EV Charger": ("⚡", "Charge the EV overnight at a lower current", lambda: f"It peaks at {w['EV Charger'].max():.1f} kW and {part('EV Charger', EVE):.0f}% of its energy lands in the evening peak. Slower charging wastes less energy and eases the load.", .05, "Peak shift"),
     "Basement": ("▥", "Put basement floor heating and office kit on a timer", lambda: f"The basement is {share('Basement'):.0f}% of usage. Heating it only when used, and switching office equipment off at night, adds up.", .15, "High impact"),
     "Bedrooms": ("☾", "Keep bedrooms cooler, around 16–18 °C", lambda: f"Bedroom heating is {share('Bedrooms'):.0f}% of usage and {part('Bedrooms', NIGHT):.0f}% of it runs overnight.", .15, "Easy"),
     "Bathroom & Upper Hall": ("♒", "Heat bathroom floors only in the morning and evening", lambda: f"This circuit is {share('Bathroom & Upper Hall'):.0f}% of usage. A schedule avoids heating an empty room all day.", .20, "Easy"),
     "Washing Room": ("◌", "Wash at 30–40 °C and time the floor heating", lambda: f"The washing room uses {share('Washing Room'):.0f}% of your electricity, with floor heating included. Full loads on cooler cycles use far less energy.", .15, "Quick win"),
     "Dishwasher & Kitchen": ("◫", "Run the dishwasher full, on the eco programme", lambda: "Eco cycles take longer but use about 15% less energy than normal cycles.", .12, "Quick win"),
     "Stove": ("▣", "Use lids and match pan size to the hob", lambda: "Lids and correctly sized pans cut cooking energy by around 10%.", .10, "Easy"),
     "Entrance & Outdoor Lights": ("☼", "Use LEDs on timers or motion sensors outdoors", lambda: f"Outdoor and entrance lights run for long dark hours here. They are {share('Entrance & Outdoor Lights'):.1f}% of usage.", .25, "Easy"),
     "Hallway & Kitchen Lights": ("✦", "Switch the remaining bulbs to LED", lambda: "LEDs use about 75% less power than incandescent or halogen bulbs.", .25, "Easy"),
     "Living Room": ("▭", "Switch the living room off at the wall when you leave", lambda: f"Living room lights and outlets are {share('Living Room'):.0f}% of usage. A smart plug stops standby draw.", .12, "Easy"),
     "Garage": ("▤", "Heat the garage only when you use it", lambda: f"The garage circuit is {share('Garage'):.1f}% of usage.", .20, "Easy"),
     "IT Equipment": ("⌁", "Check the router and network gear for power-saving modes", lambda: "It runs 24 hours a day, so small savings repeat every hour.", .10, "Maintenance"),
    }
    for dev, (icon, title, text, pct, tag) in R.items():
        if dev in kwh and kwh[dev] * pct * scale >= 0.3:
            out.append({"device": dev, "icon": icon, "title": title, "text": text(), "tag": tag,
                        "kwh": round(float(kwh[dev] * pct * scale), 1), "inr": round(float(kwh[dev] * pct * scale * TARIFF))})
    out = sorted(out, key=lambda x: -x["kwh"])[:9]
    for i, o in enumerate(out): o["priority"] = "high" if i < 2 else "medium" if i < 5 else "low"
    return {"items": out, "bill": round(tot * scale * TARIFF), "tariff": TARIFF, "co2_per_kwh": CO2}


# ───────────── Live feed (replays the recorded 10-minute readings; IoT-ready) ─────────────
OVERRIDE = {}


def live():
    d = data(); raw = d["raw10"]; i = int(time.time() // 2) % len(raw); row = raw.iloc[i]
    if "rated" not in S: S["rated"] = raw.quantile(0.95).to_dict()
    items = []; tot = 0
    for dev in raw.columns:
        o = OVERRIDE.get(dev); watts = o[0] if o and o[1] > time.time() else float(row[dev])
        tot += watts; items.append({"device": dev, "room": d["rooms"].get(dev, "Home"), "watts": round(watts), "on": watts > max(0.1 * S["rated"][dev], 5)})
    items.sort(key=lambda x: -x["watts"])
    return {"items": items, "total_w": round(tot), "time": raw.index[i].strftime("%d %b %H:%M")}


def ingest(device, watts):
    OVERRIDE[device] = (float(watts), time.time() + 20)


def device_plot_png(dark=True):
    import matplotlib; matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    dv = devices(); it = dv["items"][:10][::-1]; fg = "#e8eaff" if dark else "#1c2240"
    fig, ax = plt.subplots(figsize=(6.4, 4.0), dpi=140); fig.patch.set_alpha(0); ax.set_facecolor("none")
    bars = ax.barh([i["device"] for i in it], [i["kwh"] for i in it], color="#ffb547")
    for b, i in zip(bars, it): ax.text(b.get_width() + 1, b.get_y() + b.get_height() / 2, f"{i['kwh']} kWh", va="center", color=fg, fontsize=8)
    ax.set_xlabel(f"kWh, last {dv['days']} days (top 10 circuits)", color=fg); ax.tick_params(colors=fg, labelsize=8)
    for s in ax.spines.values(): s.set_visible(False)
    ax.set_xlim(0, max(i["kwh"] for i in it) * 1.2); fig.tight_layout()
    buf = io.BytesIO(); fig.savefig(buf, format="png", transparent=True); plt.close(fig)
    return buf.getvalue()
