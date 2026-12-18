#!/usr/bin/env python3
"""Export reproducible public demo data from the final Team 4A repository.

Does not modify the generator, estimator, solver, evaluator or private plan.
The five demos use the versioned public reference configs. Intermediate arrays
are captured from the unmodified Python functions with a temporary profiler.
Benchmark rows are anonymized; only agreed metrics and model selections appear.
"""
from __future__ import annotations

import os
for key in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[key] = "1"

import argparse
import csv
import hashlib
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
from scipy.linalg import solve_triangular
from scipy.stats import wilcoxon

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data_generator.generate import generate_case
from src.data_generator.phase2.errors import mapping_function
from src.algorithm.input import read_case_input
from src.algorithm.position import run_algorithm, _candidate
from src.algorithm.estimate import estimate_doppler
from src.algorithm.phase2.estimate import estimate_doppler_phase2
from src.algorithm.phase2.position_map import solve_map, iono_rate
from src.common.geometry import (
    orbit_state, elevation_deg, doppler_from_ephemeris, enu_axes,
    geodetic_to_ecef, interp_eph_hermite, curvature_radii,
)
from src.evaluator.evaluate import evaluate_case
from src.evaluator.validate import validate_case

LEVELS = tuple(f"L{i}" for i in range(5))
METRICS = ("horiz_m", "err_3d_m", "dop_rmse", "resid_rms", "runtime_s", "success", "coverage")


def arr(a, digits=7):
    return np.round(np.asarray(a, dtype=float), digits).tolist()


def js(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def profile_call(fn, *args, **kwargs):
    """Observe return-state diagnostics without modifying the implementation."""
    log = {"map": [], "ls": [], "fits": []}
    old = sys.getprofile()

    def profile(frame, event, value):
        if event != "return":
            return
        code = frame.f_code
        if code is generate_case.__code__:
            log["gen"] = frame.f_locals.copy()
        elif code in (estimate_doppler.__code__, estimate_doppler_phase2.__code__):
            log["estimate"] = frame.f_locals.copy()
            log["D"] = value
        elif code is _candidate.__code__:
            d = frame.f_locals.copy()
            d["result"] = value
            log["ls"].append(d)
        elif code.co_name == "fit_model" and code.co_filename.endswith("position_map.py"):
            d = frame.f_locals
            if value is not None and "chol" in d:
                log["fits"].append((d["chol"], d["with_iono"], value))
        elif code is solve_map.__code__:
            d = frame.f_locals.copy()
            d["candidate_fits"] = log["fits"][-4:]
            d["result"] = value
            log["map"].append(d)

    sys.setprofile(profile)
    try:
        result = fn(*args, **kwargs)
    finally:
        sys.setprofile(old)
    return result, log


def spectrum(x, fs, nfft, taper=True):
    z = x * np.hanning(len(x)) if taper else x
    f = np.fft.fftshift(np.fft.fftfreq(nfft, 1/fs))
    a = np.abs(np.fft.fftshift(np.fft.fft(z, nfft))) / max(np.sum(np.hanning(len(x))), 1)
    return f, 20*np.log10(np.maximum(a, 1e-9))


def clean_windows(g, starts, count):
    """Reconstruct noise-free slices with the generator's own phase convention.

    Uses exactly its frequency/amplitude grid and blockwise phase accumulation.
    No independent random process or simplified waveform is used.
    """
    starts = np.asarray(starts)
    fs = g["fs"]
    clean = np.empty((len(starts), count), complex)
    phase = 0.0
    block = int(fs)
    for first in range(0, g["count"], block):
        last = min(first+block, g["count"])
        tt = np.arange(first, last, dtype=float)/fs
        freq = np.interp(tt, g["tg"], g["f_inst"])
        a = np.interp(tt, g["tg"], g["amplitude_grid"])
        phi = phase + 2*np.pi/fs*np.cumsum(freq)
        for j in np.flatnonzero((starts < last) & (starts+count > first)):
            lo, hi = max(starts[j], first), min(starts[j]+count, last)
            clean[j, lo-starts[j]:hi-starts[j]] = a[lo-first:hi-first]*np.exp(1j*phi[lo-first:hi-first])
        phase = float(np.remainder(phi[-1], 2*np.pi))
    return clean


def en_pos(pos, rx, axes):
    return arr(np.asarray(axes) @ (np.asarray(pos)-rx), 7)


def local_quadratic(d, advanced, span):
    """Local linearized/profiled data and posterior cost, not an iteration trace."""
    fit = d["fit"] if not advanced else d["best"]["fit"]
    n = len(d["t"])
    J = np.asarray(fit.jac)
    r = np.asarray(fit.fun)
    def profile(J, r):
        A, B = J[:, :2], J[:, 2:]
        # Eliminate nuisance coefficients at each local E/N perturbation.
        if B.shape[1]:
            A = A - B @ np.linalg.lstsq(B, A, rcond=None)[0]
            r = r - B @ np.linalg.lstsq(B, r, rcond=None)[0]
        return A.T @ A, A.T @ r
    H, q = profile(J[:n], r[:n])
    Hp, qp = profile(J, r)
    x = np.linspace(-span, span, 45)
    X, Y = np.meshgrid(x, x)
    V = np.stack([X,Y], -1)
    def grid(H,q):
        z = np.einsum("...i,ij,...j->...", V,H,V) + 2*np.einsum("...i,i->...",V,q)
        z -= np.min(z)
        # Use log compression in the visual; preserve raw nonnegative costs.
        return arr(z, 6)
    return {"x":arr(x,4),"data":grid(H,q),"posterior":grid(Hp,qp)}


def export_method(result, metrics, dop, cap, iq, fs, eph, meta, truth, centers_idx):
    advanced = "best" in (cap["map"][0] if cap["map"] else {})
    D = cap["D"]
    t = D["t_s"]
    use = D["used"]
    rx = np.asarray(truth["rx_ecef_m"])
    axes = enu_axes(truth["rx_lat_deg"], truth["rx_lon_deg"])
    est_rx = np.asarray(result["ecef_m"])
    tu = t[use]
    s = (t-.5*(tu[0]+tu[-1]))/(.5*(tu[-1]-tu[0]))
    pred = doppler_from_ephemeris(eph, t, est_rx, float(meta["fc_hz"]))
    pred = pred + result["clock_offset_hz"] + result["clock_rate_coef_hz"]*s
    if result.get("model_ionosphere", False):
        pred += result["vtec_hat_tecu"]*iono_rate(eph, t, est_rx, result["lat_deg"], result["lon_deg"], float(meta["fc_hz"]))
    error = metrics["position_error_horizontal_m"]
    span = max(10.0, 3*error)
    chosen = 0 if result["start"] == "prior" else 1
    d = (cap["map"] if advanced else cap["ls"])[chosen]
    result_obj = {"result":result,"metrics":metrics,"t":arr(t,6),
                  "fine":arr(D["f_hat_hz"],8),"coarse":arr(D["f_coarse_hz"],8),
                  "rate":arr(D["fdot_hzps"],7),"contrast":arr(D["snr_db"],4),
                  "used":use.astype(int).tolist(),"pred":arr(pred,8),
                  "resid":arr(pred-D["f_hat_hz"],8),
                  "enu":en_pos(est_rx,rx,axes),
                  "local":local_quadratic(d, advanced, span)}
    spec = []
    for j in centers_idx:
        n = int(round(.5*fs))
        first = int(round(t[j]*fs-(n-1)/2))
        x = iq[first:first+n]
        tau = (np.arange(n)-(n-1)/2)/fs
        f, before = spectrum(x, fs, 65536)
        _, after = spectrum(x*np.exp(-1j*np.pi*D["fdot_hzps"][j]*tau**2), fs,65536)
        ix = np.flatnonzero(np.abs(f-D["f_coarse_hz"][j]) <= 80)[::3]
        spec.append({"f":arr(f[ix],4),"before":arr(before[ix],3),"after":arr(after[ix],3),"t":float(t[j])})
    result_obj["fine_spectra"] = spec
    if advanced:
        loc = cap["estimate"]
        st = loc["times"]; peaks = loc["peaks"]; contrasts = loc["contrasts"]
        frame_idx = np.unique(np.round(np.linspace(0,len(st)-1,220)).astype(int))
        # Full signed FFT band. Max-pool 16 adjacent bins, preserving ridge.
        image = []
        width = int(round(.128*fs))
        for k in frame_idx:
            start = int(round(st[k]*fs-(width-1)/2))
            X = np.abs(np.fft.fftshift(np.fft.fft(iq[start:start+width]*np.hanning(width),4096)))
            image.append(np.clip(20*np.log10(np.maximum(X.reshape(256,16).max(axis=1),1e-15)/(np.median(X)+1e-15)),0,70).round(1))
        result_obj["stft"] = {
            "t":arr(st[frame_idx],6),
            "f":arr(np.linspace(-fs/2+fs/512,fs/2-fs/512,256),4),
            "image":arr(np.asarray(image).T,1),
            "peaks":arr(peaks[frame_idx],3),"contrast":arr(contrasts[frame_idx],2),
            "ridge":arr(loc["coarse_track"][frame_idx],4),
            "rate":arr(loc["rate_track"][frame_idx],5),
        }
        model_names = ["M0","M2","M1","M3"]
        candidates=[]
        for start, item in zip(("prior","mirror"),cap["map"]):
            n=len(item["t"])
            for name, (chol, iono, fit) in zip(model_names,item["candidate_fits"]):
                bic=float(np.sum(fit.fun[:n]**2)+2*np.sum(np.log(np.diag(chol)))+len(fit.x)*np.log(n))
                candidates.append({"start":start,"name":name,"bic":bic,"success":bool(fit.success)})
        best=d["best"]
        cov=best["chol"] @ best["chol"].T
        ii=np.unique(np.round(np.linspace(0,len(tu)-1,48)).astype(int))
        std=np.sqrt(np.diag(cov))
        corr=cov/(std[:,None]*std[None,:])
        result_obj.update({
            "candidates":candidates,
            "cov_t":arr(tu[ii],4),"cov":arr(cov[np.ix_(ii,ii)],8),
            "corr":arr(corr[np.ix_(ii,ii)],5),
            "white":arr(solve_triangular(best["chol"],d["resid"],lower=True),6),
            "white_t":arr(tu,6),
            "sigma_white":arr(d["sigma_w"],7)
        })
    return result_obj


def demo(repo, directory, level, n_windows):
    cfg = read_json(repo/"configs"/("baseline_L0.json" if level=="L0" else f"phase2_{level}.json"))
    case = directory / level
    generated, cap = profile_call(generate_case,cfg,case)
    val = validate_case(case)
    g = cap["gen"]
    meta,eph,iq = read_case_input(case)
    truth = read_json(case/"truth"/"ground_truth.json")
    tr = np.loadtxt(case/"truth"/"truth_doppler.csv",delimiter=",",skiprows=1)
    fs = float(meta["fs_hz"]); fc = float(meta["fc_hz"])
    last = (len(iq)-1)/fs
    epoch = np.arange(.25,last-.25+1e-7,1)
    centers_idx = np.unique(np.round(np.linspace(0,len(epoch)-1,n_windows)).astype(int))
    centers = epoch[centers_idx]
    count=int(round(.020*fs))
    starts=np.round(centers*fs-(count-1)/2).astype(int)
    clean=clean_windows(g,starts,count)
    windows=[]
    for j,first in enumerate(starts):
        x = iq[first:first+count]
        f, db=spectrum(x,fs,1024)
        _, dc=spectrum(clean[j],fs,1024)
        windows.append({"time":float(centers[j]),"sample_time":arr((np.arange(count)+first)/fs,7),
                        "i":arr(x.real,6),"q":arr(x.imag,6),"clean_i":arr(clean[j].real,6),"clean_q":arr(clean[j].imag,6),
                        "f":arr(f[::2],4),"spec":arr(db[::2],3),"clean_spec":arr(dc[::2],3)})
    # Every curve uses the actual generator's intermediate arrays.
    tg=g["tg"]; active=np.arange(0,last+1e-7,.25)
    i=np.minimum(np.round(active/g["dt_f"]).astype(int),len(tg)-1)
    t=tg[i]
    r,v=orbit_state(g["orbit"],g["t_start"]+t)
    rp,vp=interp_eph_hermite(eph,t)
    true_rx=np.asarray(truth["rx_ecef_m"])
    el=elevation_deg(g["orbit"],g["t_start"]+t,true_rx,g["lat"],g["lon"])
    rho=g["ranges"][i]
    public_geo=doppler_from_ephemeris(eph,t,true_rx,fc)
    A=g["amplitude_grid"][i]
    vtec= np.zeros_like(t)
    mapping=np.zeros_like(t)
    stec=np.zeros_like(t)
    if level=="L4":
        vtec=float(cfg["vtec_tecu"])+float(cfg.get("vtec_rate_tecu_per_s",0))*(t-.5*tg[-1])
        mapping=mapping_function(np.deg2rad(el),float(cfg["iono_shell_m"]))
        stec=float(cfg["k_top"])*vtec*mapping
    # 2D orthographic projection through the receiver radial axis.
    er=true_rx/np.linalg.norm(true_rx)
    k=int(np.argmin(np.abs(t-truth["t_tca_s"])))
    et=v[k]-np.dot(v[k],er)*er
    et/=np.linalg.norm(et)
    projection=np.stack([et,er],axis=1)
    signal={
        "t":arr(t,5),"geo":arr(g["f_geo"][i],7),"inst":arr(np.interp(t,tr[:,0],tr[:,2]),7),
        "clock":arr(g["df_clock"][i],7),"clock_deterministic":arr(fc*g["ppm"]*1e-6+g["drift_hzps"]*(t-.5*tg[-1]),7),
        "iono":arr(g["df_iono"][i],7),"public_geo":arr(public_geo,7),
        "orbit_bias":arr(public_geo-g["f_geo"][i],7),"range_km":arr(rho/1000,5),"el":arr(el,5),
        "amplitude":arr(A,6),"snr":arr(10*np.log10(A*A/g["sigma2"]),5),
        "pos":arr(r/1000,5),"vel":arr(v/1000,6),"public_pos":arr(rp/1000,5),
        "public_vel":arr(vp/1000,6),"delta_r":arr(rp-r,5),"delta_v":arr(vp-v,7),
        "orbit2d":arr(r@projection/1000,5),"pub2d":arr(rp@projection/1000,5),
        "velocity2d":arr(v@projection/1000,6),
        "rx2d":arr(true_rx@projection/1000,5),
        "vtec":arr(vtec,5),"mapping":arr(mapping,6),"stec":arr(stec,6),
    }
    axes=enu_axes(truth["rx_lat_deg"],truth["rx_lon_deg"])
    prior=meta["prior"]
    prior_xyz=geodetic_to_ecef(prior["lat_deg"],prior["lon_deg"],meta["rx_height_m"])
    methods={}
    for name in ("baseline","phase2"):
        result, cap=profile_call(run_algorithm,case,method=name)
        metrics=evaluate_case(case)
        assert result["success"] and metrics["success"], (level,name)
        dop=np.loadtxt(case/"output"/"doppler_estimates.csv",delimiter=",",skiprows=1)
        methods[name]=export_method(result,metrics,dop,cap,iq,fs,eph,meta,truth,centers_idx)
        print(level,name,round(metrics["position_error_horizontal_m"],3),flush=True)
    # Only the public sample configs/truth are included, never private challenge rows.
    return {"level":level,"meta":meta,"config":cfg,"generated":generated,"validation":val,
            "truth":truth,"signal":signal,"windows":windows,"methods":methods,
            "eph_sample":arr(eph[:5],6),"truth_sample":arr(tr[:5],7),
            "truth_t":arr(tr[:,0],6),"truth_f":arr(tr[:,2],8),
            "prior_enu":en_pos(prior_xyz,true_rx,axes),
            "iq_sha256":hashlib.sha256((case/"input"/"iq.bin").read_bytes()).hexdigest()}


def export_benchmark(repo):
    path=repo/"artifacts"/"phase2_map_mc6_2026-12-18.csv"
    rows=list(csv.DictReader(path.open(encoding="utf-8-sig")))
    out={"source":str(path.relative_to(repo)),"rows":len(rows),"levels":{}}
    for level in LEVELS:
        subset=[r for r in rows if r["lvl"]==level]
        ids=sorted(set(r["case"] for r in subset))
        grouped={(r["case"],r["method"]):r for r in subset}
        metrics={}
        for metric in METRICS:
            b=[]; m=[]
            for name in ids:
                def value(row):
                    if metric=="success":
                        return float(row["success"].lower()=="true")
                    if metric=="coverage":
                        return float(row["n_used"])/float(row["n_total"])
                    return float(row[metric]) if row[metric] else None
                b.append(value(grouped[name,"baseline"]))
                m.append(value(grouped[name,"phase2"]))
            assert all(x is not None and np.isfinite(x) for x in b+m)
            b,m=np.asarray(b),np.asarray(m); d=m-b
            def stats(x):
                return {"mean":float(x.mean()),"median":float(np.median(x)),"p95":float(np.percentile(x,95)),
                        "q1":float(np.percentile(x,25)),"q3":float(np.percentile(x,75)),
                        "min":float(np.min(x)),"max":float(np.max(x))}
            rng=np.random.default_rng(0)
            ci=np.percentile(np.median(rng.choice(d,(5000,len(d))),axis=1),[2.5,97.5])
            p=float(wilcoxon(m,b).pvalue) if np.any(d!=0) else 1.
            metrics[metric]={"baseline":stats(b),"phase2":stats(m),"b":b.tolist(),"m":m.tolist(),
                             "difference":d.tolist(),"median_difference":float(np.median(d)),
                             "ci":ci.tolist(),"p":p,"win":float(np.mean(m>b) if metric in ("coverage","success") else np.mean(m<b))}
        out["levels"][level]={"n":len(ids),"metrics":metrics,"models":{
            "rw":sum(grouped[name,"phase2"]["model_rw"].lower()=="true" for name in ids),
            "iono":sum(grouped[name,"phase2"]["model_iono"].lower()=="true" for name in ids)}}
    return out


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--repo",type=Path,default=ROOT)
    ap.add_argument("--template",type=Path,default=ROOT/"assets"/"web_template.html")
    ap.add_argument("--output",type=Path,default=ROOT/"index.html")
    ap.add_argument("--json",type=Path,default=None)
    ap.add_argument("--windows",type=int,default=21)
    args=ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="g4a_web_") as td:
        cases=[demo(args.repo,Path(td),level,args.windows) for level in LEVELS]
    assert cases[2]["iq_sha256"]==cases[3]["iq_sha256"], "L2 and L3 reference IQ should match"
    data={"demos":cases,"benchmark":export_benchmark(args.repo),"schema":"g4a-web-1",
          "source":"configs public L0-L4; generator + both solvers + evaluator; benchmark CSV 2026-12-18"}
    serialized=js(data).replace("</","<\\/")
    if args.json:
        args.json.parent.mkdir(parents=True,exist_ok=True)
        args.json.write_text(serialized,encoding="utf-8")
    template=args.template.read_text(encoding="utf-8")
    assert template.count("__G4A_DATA__")==1
    args.output.parent.mkdir(parents=True,exist_ok=True)
    args.output.write_text(template.replace("__G4A_DATA__",serialized),encoding="utf-8")
    print("Exported",args.output,args.output.stat().st_size,flush=True)

if __name__=="__main__":
    main()
