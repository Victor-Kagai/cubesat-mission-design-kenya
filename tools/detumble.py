"""B-dot detumbling of a 3U CubeSat after deployment.

Rigid-body dynamics (Euler + quaternion), tilted-dipole geomagnetic field along
the SGP4 orbit, gravity-gradient torque, a noisy magnetometer and saturated
magnetorquers. Runs many tip-off cases at once (vectorised RK4).

Control law (normalised B-dot):  m = -(k/|B|) * d(B/|B|)/dt,  saturated per axis.
Gain reference (Avanzini & Giulietti, 2012):
    k* = 2 * n * (1 + sin(xi_m)) * J_min
with n the orbital mean motion and xi_m the inclination of the orbit relative
to the geomagnetic equator.
"""
import json, os
import numpy as np
from common import *

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "data")

# --- Spacecraft -------------------------------------------------------------
MASS = 4.0                                   # kg
DIM = np.array([0.10, 0.10, 0.34])           # m (x, y, z = long axis)
J = MASS / 12 * np.array([DIM[1]**2 + DIM[2]**2, DIM[0]**2 + DIM[2]**2, DIM[0]**2 + DIM[1]**2])
M_MAX = 0.2                                  # A m^2 per axis (typical CubeSat magnetorquer)
MAG_NOISE_T = 100e-9                         # 1-sigma magnetometer noise per axis
DUTY = 0.8                                   # fraction of each 1 s cycle the torquers are on
DT = 1.0                                     # s, control cycle and integration step
W0_DEG = 10.0                                # deg/s tip-off rate magnitude
W_DONE_DEG = 0.5                             # deg/s, hand-over threshold to fine pointing
ALT = 500.0

# Earth dipole (approximate 2025 geomagnetic north pole ~80.8N, 72.6W; B0 at equator surface)
B0 = 3.0e-5
POLE_LAT, POLE_LON = 80.8, -72.6


def dipole_axis_ecef():
    la, lo = POLE_LAT * DEG, POLE_LON * DEG
    return np.array([np.cos(la) * np.cos(lo), np.cos(la) * np.sin(lo), np.sin(la)])


def field_eci(r_eci, jd):
    """Tilted-dipole field (T) at ECI positions (3,N)."""
    th = gmst(jd)
    m_e = dipole_axis_ecef()
    m = np.array([np.cos(th) * m_e[0] - np.sin(th) * m_e[1],
                  np.sin(th) * m_e[0] + np.cos(th) * m_e[1],
                  np.full_like(th, m_e[2])])
    # dipole of moment pointing to geographic south (field points north at equator)
    rn = np.linalg.norm(r_eci, axis=0)
    rh = r_eci / rn
    k = -B0 * (RE / rn) ** 3
    return k * (3 * np.sum(m * rh, axis=0) * rh - m)


def q_to_dcm(q):
    """Inertial->body DCM for scalar-last quaternions q (N,4)."""
    x, y, z, w = q.T
    return np.stack([
        np.stack([1 - 2*(y*y + z*z), 2*(x*y + z*w), 2*(x*z - y*w)], -1),
        np.stack([2*(x*y - z*w), 1 - 2*(x*x + z*z), 2*(y*z + x*w)], -1),
        np.stack([2*(x*z + y*w), 2*(y*z - x*w), 1 - 2*(x*x + y*y)], -1)], 1)


def qdot(q, w):
    x, y, z, s = q.T
    wx, wy, wz = w.T
    return 0.5 * np.stack([s*wx - z*wy + y*wz, z*wx + s*wy - x*wz, -y*wx + x*wy + s*wz, -x*wx - y*wy - z*wz], -1)


def wdot(w, torque):
    return (torque - np.cross(w, w * J)) / J


def gain_reference():
    n = np.sqrt(MU / (RE + ALT) ** 3)
    inc = sso_inclination(ALT) * DEG
    xi_m = inc + 9.2 * DEG          # approx. inclination to the geomagnetic equator (pole tilt ~9.2 deg)
    xi_m = min(xi_m, np.pi - xi_m)
    return 2 * n * (1 + np.sin(xi_m)) * J.min()


def simulate(k_gain, n_runs=40, hours=8.0, seed=7, m_max=M_MAX, noise=MAG_NOISE_T, record=False):
    rng = np.random.default_rng(seed)
    sat = make_satrec(ALT)
    steps = int(hours * 3600 / DT)
    t = np.arange(steps + 1) * DT
    r, v, jd = propagate(sat, EPOCH0, t)
    B_i = field_eci(r, jd)                                       # (3, steps+1)
    # initial conditions
    d = rng.normal(size=(n_runs, 3)); d /= np.linalg.norm(d, axis=1)[:, None]
    w = d * W0_DEG * DEG
    q = rng.normal(size=(n_runs, 4)); q /= np.linalg.norm(q, axis=1)[:, None]
    B_prev = None
    rate_hist = np.empty((steps + 1, n_runs))
    rate_hist[0] = np.linalg.norm(w, axis=1) / DEG
    m_hist = np.zeros(steps)
    if record:
        w_rec = np.empty((steps + 1, n_runs, 3)); w_rec[0] = w
        m_rec = np.zeros((steps, n_runs, 3))
    for i in range(steps):
        C = q_to_dcm(q)
        Bb = np.einsum('nij,j->ni', C, B_i[:, i])
        meas = Bb + rng.normal(scale=noise, size=Bb.shape)
        if B_prev is None:
            m = np.zeros_like(meas)
        else:
            # normalised B-dot (Avanzini & Giulietti): m = -(k/|B|) d(B/|B|)/dt
            bn = np.linalg.norm(meas, axis=1)[:, None]
            bdot = (meas / bn - B_prev / np.linalg.norm(B_prev, axis=1)[:, None]) / DT
            m = np.clip(-k_gain / bn * bdot, -m_max, m_max)
        B_prev = meas
        # gravity gradient torque
        rb = np.einsum('nij,j->ni', C, r[:, i] / np.linalg.norm(r[:, i]))
        n2 = MU / np.linalg.norm(r[:, i]) ** 3          # 1/s^2 (km units cancel)
        gg = 3 * n2 * np.cross(rb, rb * J)

        def f(q_, w_):
            tq = DUTY * np.cross(m, np.einsum('nij,j->ni', q_to_dcm(q_), B_i[:, i])) + gg
            return qdot(q_, w_), wdot(w_, tq)
        k1q, k1w = f(q, w)
        k2q, k2w = f(q + 0.5 * DT * k1q, w + 0.5 * DT * k1w)
        k3q, k3w = f(q + 0.5 * DT * k2q, w + 0.5 * DT * k2w)
        k4q, k4w = f(q + DT * k3q, w + DT * k3w)
        q = q + DT / 6 * (k1q + 2 * k2q + 2 * k3q + k4q)
        w = w + DT / 6 * (k1w + 2 * k2w + 2 * k3w + k4w)
        q /= np.linalg.norm(q, axis=1)[:, None]
        rate_hist[i + 1] = np.linalg.norm(w, axis=1) / DEG
        if record:
            w_rec[i + 1] = w; m_rec[i] = m
        m_hist[i] = np.mean(np.abs(m) >= m_max * 0.999)
    # detumble time: first time the rate stays below threshold for the rest of the run
    below = rate_hist < W_DONE_DEG
    t_done = []
    for j in range(n_runs):
        bad = np.where(~below[:, j])[0]
        idx = bad[-1] + 1 if len(bad) else 0
        t_done.append(t[idx] / 3600 if idx <= steps else np.nan)
    out = dict(t_h=t, rate=rate_hist, t_done_h=np.array(t_done), sat_frac=m_hist)
    if record:
        out.update(w=w_rec, m=m_rec, B_eci=B_i)
    return out


def main():
    k_ref = gain_reference()
    period_h = period_min(ALT) / 60
    cases = {}
    for label, mult in (("0.3 k*", 0.3), ("k*", 1.0), ("3 k*", 3.0), ("10 k*", 10.0)):
        s = simulate(k_ref * mult)
        td = s["t_done_h"]
        tdi = np.where(np.isnan(td), np.inf, td)          # not detumbled within the run = infinite
        cases[label] = dict(k=k_ref * mult, median_h=float(np.median(tdi)), p90_h=float(np.percentile(tdi, 90)),
                            max_h=float(np.max(tdi)), not_done=int(np.isnan(td).sum()), n_runs=len(td),
                            final_rate_med=float(np.median(s["rate"][-1])),
                            sat_frac_first_orbit=float(np.mean(s["sat_frac"][:int(period_h * 3600)])))
        print(label, cases[label], flush=True)
        if mult == 1.0:
            np.savez_compressed(os.path.join(OUT, "detumble_ref.npz"), t_h=s["t_h"][::10] / 3600,
                                rate=s["rate"][::10], t_done_h=td)
    json.dump(dict(J=J.tolist(), mass=MASS, m_max=M_MAX, noise_T=MAG_NOISE_T, duty=DUTY, w0_deg=W0_DEG,
                   w_done_deg=W_DONE_DEG, k_ref=k_ref, period_h=period_h, cases=cases),
              open(os.path.join(OUT, "detumble.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
