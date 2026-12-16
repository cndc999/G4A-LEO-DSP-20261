#!/usr/bin/env python3
"""Reproduce presentation PNGs from existing generated case; no hardcoded data."""
from __future__ import annotations
from pathlib import Path
import sys
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.common.geometry import enu_axes


def main():
    case = ROOT/'data'/'baseline'/'base_L0'
    artifact = ROOT/'artifacts'
    artifact.mkdir(exist_ok=True)
    tr = np.loadtxt(case/'truth'/'truth_doppler.csv', delimiter=',', skiprows=1)
    de = np.loadtxt(case/'output'/'doppler_estimates.csv', delimiter=',', skiprows=1)
    meta = json.loads((case/'input'/'meta.json').read_text(encoding='utf-8'))
    fig, ax = plt.subplots(figsize=(10, 4.7))
    ax.plot(tr[:,0], tr[:,1], lw=2.1, label='Geometric Doppler (ground truth)')
    ax.plot(de[:,0], de[:,1], '.', ms=1.8, label='FFT/dechirp estimates (from IQ)')
    ax.axhline(0, color='0.45', lw=0.8)
    ax.set_xlabel('Time after first received I/Q sample (s)')
    ax.set_ylabel('Doppler frequency (Hz)')
    ax.set_title('LEO L0: simulated Doppler curve - one pass')
    ax.grid(alpha=0.22)
    ax.legend(loc='best')
    fig.tight_layout()
    fig.savefig(artifact/'doppler_curve.png', dpi=150)
    plt.close(fig)

    eph = np.loadtxt(case/'input'/'ephemeris.csv', delimiter=',', skiprows=1)
    from src.common.geometry import geodetic_to_ecef
    prior = meta['prior']
    # Visualization-only reference point: the true receiver can be read by this
    # *presentation script* but not by the algorithm.
    gt = json.loads((case/'truth'/'ground_truth.json').read_text(encoding='utf-8'))
    lat, lon = float(gt['rx_lat_deg']), float(gt['rx_lon_deg'])
    rrx = np.asarray(gt['rx_ecef_m'])
    diff = eph[:,1:4]-rrx
    up = enu_axes(lat, lon)[2]
    elev = np.rad2deg(np.arcsin(np.clip((diff@up)/np.linalg.norm(diff,axis=1),-1,1)))
    ok = (eph[:,0]>=0) & (eph[:,0]<=tr[-1,0])
    fig, ax=plt.subplots(figsize=(10,4.7))
    ax.plot(eph[ok,0],elev[ok],lw=2.2,label='Elevation from receiver')
    ax.axhline(float(meta['el_mask_deg']),color='0.5',ls='--',label='Visibility mask')
    ax.set_xlabel('Time after first received I/Q sample (s)')
    ax.set_ylabel('Elevation (degrees)')
    ax.set_title('LEO L0: generated satellite pass, receiver at Hanoi')
    ax.grid(alpha=0.22)
    ax.legend(loc='best')
    fig.tight_layout()
    fig.savefig(artifact/'elevation_curve.png',dpi=150)
    plt.close(fig)
    print('Saved',artifact/'doppler_curve.png', 'and', artifact/'elevation_curve.png')

if __name__=='__main__': main()
