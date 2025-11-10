# servicecenter_fasttrack.py
# Scenario: Snabbspår / självservice för 30 % av kunderna (kortare service)
# Effekt: minskad väntetid hela dagen utan extra personal

import os
import simpy, random, math, statistics
import matplotlib.pyplot as plt
from datetime import datetime

# ---- utdatamapp ----
OUT_DIR = os.path.join(os.path.expanduser("~"), "Downloads", "simpy_outputs")
os.makedirs(OUT_DIR, exist_ok=True)
print("Sparar figurer i:", OUT_DIR)

# ---- basparametrar ----
OPEN_H, OPEN_M = 8, 0
SIM_HOURS      = 8.5
SIM_TIME       = int(SIM_HOURS * 60)   # 510 minuter
WARMUP         = 15.0
STAFF          = 2                     # personal
MEAN_SERVICE   = 6.0                   # genomsnittlig servicetid (min)
REPS           = 40
SEED           = 12345

# ---- snabbspår / självservice ----
FAST_PROB = 0.30           # 30 % av kunderna är snabbspår
MEAN_SERVICE_FAST = 2.0    # snabba ärenden tar i snitt 2 min

WINDOWS = [
    ("08:00–12:00", 0.0,   240.0),
    ("12:00–13:00", 240.0, 300.0),
    ("13:00–16:30", 300.0, 510.0),
]
WINDOW_MIDS = [(a+b)/2.0 for _, a, b in WINDOWS]

# ---- λ(t): ankomstintensitet (studenter/h) ----
def lam_at(t_min):
    if t_min < 120.0: lam_h = 12.0
    elif t_min < 240.0: lam_h = 18.0
    elif t_min < 270.0:
        x = (t_min - 240.0) / 30.0; lam_h = (1 - x) * 22.0 + x * 30.0
    elif t_min < 300.0: lam_h = 30.0
    elif t_min < 330.0:
        x = (t_min - 300.0) / 30.0; lam_h = (1 - x) * 26.0 + x * 18.0
    elif t_min < 390.0: lam_h = 16.0
    else: lam_h = 12.0
    return lam_h / 60.0  # /min

# ---- hjälp ----
def window_index(t):
    for i, (_, a, b) in enumerate(WINDOWS):
        if a <= t < b: return i
    return None

def overlap(a1, b1, a2, b2):
    s, e = max(a1, a2), min(b1, b2)
    return max(0.0, e - s)

def mean_ci(values):
    if not values: return (0.0, 0.0, 0.0)
    m = statistics.mean(values)
    half = 1.96 * (statistics.stdev(values) / math.sqrt(len(values))) if len(values) > 1 else 0.0
    return (m, m - half, m + half)

def minutes_to_hhmm(mins_from_open, open_h=OPEN_H, open_m=OPEN_M):
    total = open_h*60 + open_m + mins_from_open
    hh = int(total // 60); mm = int(total % 60)
    return f"{hh:02d}:{mm:02d}"

# ---- ett replikat ----
def simulate_one_rep(seed):
    random.seed(seed)
    env = simpy.Environment()
    server = simpy.Resource(env, capacity=STAFF)

    waits, arrivals_seq = [], []
    waits_win = [0.0]*len(WINDOWS); waits_win_n = [0]*len(WINDOWS)

    busy_area_win = [0.0]*len(WINDOWS)
    busy_count, last_busy_t = 0, 0.0

    def busy_update(now):
        nonlocal last_busy_t
        a, b = last_busy_t, now
        a_clip = max(a, WARMUP)
        if b > a_clip:
            for i, (_, wa, wb) in enumerate(WINDOWS):
                dt = overlap(a_clip, b, wa, wb)
                if dt > 0: busy_area_win[i] += busy_count * dt
        last_busy_t = now

    cap_area_win = [0.0]*len(WINDOWS)
    cap_curr, last_cap_t = STAFF, 0.0
    def cap_update(now):
        nonlocal last_cap_t
        a, b = last_cap_t, now
        a_clip = max(a, WARMUP)
        if b > a_clip:
            for i, (_, wa, wb) in enumerate(WINDOWS):
                dt = overlap(a_clip, b, wa, wb)
                if dt > 0: cap_area_win[i] += cap_curr * dt
        last_cap_t = now

    thr_win_n = [0]*len(WINDOWS)
    lam_max = 30.0 / 60.0

    def arrivals():
        while env.now < SIM_TIME:
            ia = random.expovariate(lam_max)
            yield env.timeout(ia)
            t = env.now
            if t >= SIM_TIME: break
            if random.random() <= (lam_at(t) / lam_max):
                env.process(job(t))

    def job(arrival_time):
        nonlocal busy_count
        req = server.request()
        yield req
        start = env.now
        wait = start - arrival_time
        waits.append(wait)
        arrivals_seq.append(arrival_time)

        wi = window_index(arrival_time)
        if wi is not None:
            waits_win[wi] += wait
            waits_win_n[wi] += 1

        busy_update(start)
        busy_count += 1

        # ---- snabbspår: välj servicetid ----
        if random.random() < FAST_PROB:
            mean_srv = MEAN_SERVICE_FAST
        else:
            mean_srv = MEAN_SERVICE
        service = random.expovariate(1.0 / mean_srv)
        yield env.timeout(service)

        end = env.now
        busy_update(end)
        busy_count -= 1
        yield server.release(req)

        if end >= WARMUP:
            wi_end = window_index(end)
            if wi_end is not None:
                thr_win_n[wi_end] += 1

    cap_update(0.0)
    env.process(arrivals())
    env.run(until=SIM_TIME)
    busy_update(SIM_TIME)
    cap_update(SIM_TIME)

    rho_win, thr_win = [], []
    for i, (_, wa, wb) in enumerate(WINDOWS):
        cap_area = cap_area_win[i]
        rho = (busy_area_win[i] / cap_area) if cap_area > 0 else 0.0
        rho_win.append(rho)
        eff = max(0.0, min(wb, SIM_TIME) - max(wa, WARMUP))
        thr = (thr_win_n[i] / (eff / 60.0)) if eff > 0 else 0.0
        thr_win.append(thr)

    avg_wait = statistics.mean(waits) if waits else 0.0
    avg_wait_win = [(waits_win[i]/waits_win_n[i]) if waits_win_n[i] > 0 else 0.0
                    for i in range(len(WINDOWS))]

    return {
        "avg_wait": avg_wait,
        "avg_wait_win": avg_wait_win,
        "rho_win": rho_win,
        "thr_win": thr_win,
        "waits_seq": waits,
        "arrivals_seq": arrivals_seq,
    }

# ---- plottning ----
def plot_wait_scatter_by_time(arrivals_seq, waits_seq):
    plt.figure(figsize=(10,7))
    plt.scatter(arrivals_seq, waits_seq, s=40, edgecolors="black")
    plt.title(f"Waiting Time vs. Time of Day (Staff: {STAFF}, 30% fast-track)")
    plt.ylabel("Waiting Time (minutes)")
    plt.xlabel("Time of day")
    xticks = list(range(0, SIM_TIME+1, 60))
    plt.xticks(xticks, [minutes_to_hhmm(t) for t in xticks])
    plt.grid(True, linestyle="--", alpha=0.7)
    plt.tight_layout()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(OUT_DIR, f"svc_wait_scatter_time_{ts}.png")
    plt.savefig(out, dpi=150)
    plt.show()
    print("Tids-scatter sparad som:", out)
    return out

def plot_interval_scatter(mid_times, y_values, title, ylabel, fname_base):
    plt.figure(figsize=(10,6))
    plt.scatter(mid_times, y_values, s=80, edgecolors="black")
    plt.title(title)
    plt.ylabel(ylabel)
    plt.xlabel("Time of day")
    xticks = list(range(0, SIM_TIME+1, 60))
    plt.xticks(xticks, [minutes_to_hhmm(t) for t in xticks])
    plt.grid(True, linestyle="--", alpha=0.7)
    plt.tight_layout()
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    out = os.path.join(OUT_DIR, f"{fname_base}_{ts}.png")
    plt.savefig(out, dpi=150)
    plt.show()
    print("Sparad:", out)
    return out

def print_block(title, rows):
    if title: print(title)
    for label, vals in rows:
        m, lo, hi = mean_ci(vals)
        print(f"{label:<20} medel={m:.2f}, 95% KI=({lo:.2f}, {hi:.2f})")
    print()

# ---- main ----
def main():
    random.seed(SEED)
    results = [simulate_one_rep(SEED + i) for i in range(REPS)]

    avg_wait_win_series = list(zip(*[r["avg_wait_win"] for r in results]))
    rho_win_series      = list(zip(*[r["rho_win"]      for r in results]))
    thr_win_series      = list(zip(*[r["thr_win"]      for r in results]))
    total_wait_series   = [r["avg_wait"] for r in results]

    print(f"Servicecenter (öppet 08:00–16:30, lunch 12:00–13:00)")
    print(f"STAFF={STAFF}, MEAN_SERVICE={MEAN_SERVICE:.1f} min, FAST_PROB={FAST_PROB*100:.0f} %, FAST_MEAN={MEAN_SERVICE_FAST:.1f} min, REPS={REPS}\n")

    m, lo, hi = mean_ci(total_wait_series)
    print(f"TOTAL väntetid (min): medel={m:.2f}, 95% KI=({lo:.2f}, {hi:.2f})\n")

    wait_rows = [(f"{lbl} väntetid (min):", list(avg_wait_win_series[i])) for i,(lbl,_,_) in enumerate(WINDOWS)]
    print_block("", wait_rows)

    rho_rows  = [(f"{lbl} utnyttjande ρ:", list(rho_win_series[i])) for i,(lbl,_,_) in enumerate(WINDOWS)]
    print_block("", rho_rows)

    thr_rows  = [(f"{lbl} throughput (/h):", list(thr_win_series[i])) for i,(lbl,_,_) in enumerate(WINDOWS)]
    print_block("", thr_rows)

    one = simulate_one_rep(SEED + 999)
    f1 = plot_wait_scatter_by_time(one["arrivals_seq"], one["waits_seq"])

    wait_means = [statistics.mean(s) for s in avg_wait_win_series]
    rho_means  = [statistics.mean(s) for s in rho_win_series]
    thr_means  = [statistics.mean(s) for s in thr_win_series]

    f2 = plot_interval_scatter(WINDOW_MIDS, wait_means, "Väntetid per tidsintervall (medel, punkter)", "minuter", "svc_wait_points_time")
    f3 = plot_interval_scatter(WINDOW_MIDS, rho_means,  "Utnyttjande (ρ) per tidsintervall (punkter)", "andel aktiv", "svc_rho_points_time")
    f4 = plot_interval_scatter(WINDOW_MIDS, thr_means,  "Throughput per tidsintervall (punkter)", "ärenden per timme", "svc_thr_points_time")

    print("Bilder sparade som:")
    print(f"  {f1}\n  {f2}\n  {f3}\n  {f4}")

if __name__ == "__main__":
    main()
