"""Fast sanity tests; no large generator run needed."""
import json
from pathlib import Path
import numpy as np
from src.common.geometry import geodetic_to_ecef,ecef_to_geodetic,design_pass,orbit_state

ROOT=Path(__file__).resolve().parents[1]


def test_config_and_template_paths():
    cfg=json.loads((ROOT/'configs'/'baseline_L0.json').read_text())
    assert cfg['error_level']=='L0'
    assert cfg['interface_version']=='0.1-draft'
    assert cfg['fs_hz']==8000
    assert (ROOT/'src'/'data_generator'/'generate.py').is_file()


def test_wgs84_roundtrip():
    p=geodetic_to_ecef(21.0285,105.8542,0)
    lat,lon,h=ecef_to_geodetic(p)
    assert abs(lat-21.0285)<1e-8 and abs(lon-105.8542)<1e-8
    assert abs(h)<1e-3


def test_ecef_orbit_velocity_finite_difference():
    cfg=json.loads((ROOT/'configs'/'baseline_L0.json').read_text())
    r=geodetic_to_ecef(cfg['rx_lat_deg'],cfg['rx_lon_deg'],cfg['rx_h_m'])
    orb=design_pass(cfg,r)
    t=np.array([10.0])
    dt=.01
    rp,_=orbit_state(orb,t+dt)
    rm,_=orbit_state(orb,t-dt)
    _,v=orbit_state(orb,t)
    assert np.linalg.norm((rp-rm)/(2*dt)-v)<.005


def test_binary_and_header_if_generated():
    case=ROOT/'data'/'baseline'/'base_L0'
    meta_file=case/'input'/'meta.json'
    if not meta_file.is_file():
        return
    meta=json.loads(meta_file.read_text())
    assert (case/'input'/'iq.bin').stat().st_size==8*int(meta['num_samples'])
    assert (case/'input'/'ephemeris.csv').open().readline().strip()=='t_s,x_m,y_m,z_m,vx_mps,vy_mps,vz_mps'
