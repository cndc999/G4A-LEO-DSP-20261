#!/usr/bin/env python3
"""Read the L0 binary format without needing the algorithm source.

Binary layout: little-endian float32 I0, Q0, I1, Q1, ... (8 bytes/complex sample).
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import numpy as np

ROOT=Path(__file__).resolve().parents[1]

def main() -> None:
    p=argparse.ArgumentParser()
    p.add_argument("--case-dir",type=Path,default=ROOT/'data'/'baseline'/'base_L0')
    p.add_argument("--count",type=int,default=12)
    args=p.parse_args()
    ip=args.case_dir/'input'
    meta=json.loads((ip/'meta.json').read_text(encoding='utf-8'))
    fs=float(meta['fs_hz'])
    iq_path=ip/'iq.bin'
    raw=np.memmap(iq_path,dtype='<f4',mode='r')
    assert raw.size%2==0, 'Binary length not divisible by 8 bytes'
    assert raw.size//2==int(meta['num_samples']), 'num_samples != binary file length'
    print('case_id:',meta['case_id'])
    print('samples:',raw.size//2,'size_bytes:',iq_path.stat().st_size,'fs_hz:',fs)
    print('index,t_s,I,Q')
    for i in range(min(args.count,raw.size//2)):
        print(f'{i},{i/fs:.6f},{raw[i*2]:+.8f},{raw[i*2+1]:+.8f}')
    print('ephemeris header:',(ip/'ephemeris.csv').open().readline().strip())
    print('meta keys:',', '.join(sorted(meta.keys())))
    print('Truth is not needed to read this input-only case.')

if __name__=='__main__': main()
