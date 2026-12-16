"""Windowed FFT + dechirped FFT estimator; reads I/Q, never truth."""
from __future__ import annotations
import numpy as np


def load_iq(path, n_expected: int) -> np.ndarray:
    raw = np.fromfile(path, dtype='<f4')
    if len(raw) != 2*n_expected or not np.all(np.isfinite(raw)):
        raise ValueError('Invalid I/Q format or sample count')
    pair = raw.reshape(-1, 2)
    return pair[:, 0].astype(np.complex64) + 1j*pair[:, 1].astype(np.complex64)


def _peak_refine(spectrum: np.ndarray, center_index: int) -> float:
    if center_index < 1 or center_index > len(spectrum)-2:
        return 0.0
    y = np.log(np.maximum(spectrum[center_index-1:center_index+2], 1e-15))
    denominator = y[0]-2*y[1]+y[2]
    if abs(denominator) < 1e-12:
        return 0.0
    return float(np.clip(0.5*(y[0]-y[2])/denominator, -0.5, 0.5))


def _local_quadratic(t: np.ndarray, f: np.ndarray, k: int, half: int,
                     used: np.ndarray | None = None) -> np.ndarray:
    ix = np.arange(max(k-half, 0), min(k+half+1, len(t)))
    if used is not None:
        ix = ix[used[ix]]
    if len(ix) < 4:
        return np.array([0.0, 0.0, f[k]])
    return np.polyfit(t[ix]-t[k], f[ix], 2)


def estimate_doppler(iq: np.ndarray, fs: float, hop_s: float = 1.0,
                     coarse_s: float = 0.1, fine_s: float = 0.5) -> dict:
    nc, nf = int(round(coarse_s*fs)), int(round(fine_s*fs))
    if len(iq) < nf or min(nc, nf) < 20:
        raise ValueError('Insufficient I/Q duration or invalid FFT window')
    t_last = (len(iq)-1)/fs
    centers = np.arange(fine_s/2, t_last-fine_s/2+1e-9, hop_s)
    nfft_c, nfft_f = 8192, 65536
    wc, wf = np.hanning(nc), np.hanning(nf)
    f_axis_c = np.fft.fftshift(np.fft.fftfreq(nfft_c, d=1/fs))
    f_axis_f = np.fft.fftshift(np.fft.fftfreq(nfft_f, d=1/fs))
    coarse = np.empty(len(centers))
    fine = np.empty(len(centers))
    snr = np.empty(len(centers))
    tau = (np.arange(nf)-(nf-1)/2)/fs

    def cut(tc, count):
        start = int(round(tc*fs-(count-1)/2))
        if start < 0 or start+count > len(iq):
            raise ValueError('FFT window out of signal bounds')
        return iq[start:start+count]

    for k, center in enumerate(centers):
        X = np.abs(np.fft.fftshift(np.fft.fft(cut(center, nc)*wc, nfft_c)))
        i = int(np.argmax(X))
        coarse[k] = f_axis_c[i] + _peak_refine(X, i)*fs/nfft_c
    fdot = np.array([_local_quadratic(centers, coarse, k, 5)[1]
                     for k in range(len(centers))])

    for k, center in enumerate(centers):
        cleaned = cut(center, nf)*wf*np.exp(-1j*np.pi*fdot[k]*tau**2)
        X = np.abs(np.fft.fftshift(np.fft.fft(cleaned, nfft_f)))
        band = np.flatnonzero(np.abs(f_axis_f-coarse[k]) <= 5.0)
        if len(band) == 0:
            raise ValueError('No bins inside fine-search band')
        i = int(band[np.argmax(X[band])])
        fine[k] = f_axis_f[i] + _peak_refine(X, i)*fs/nfft_f
        snr[k] = 20*np.log10(max(X[i], 1e-15)/max(np.median(X), 1e-15))

    used = snr >= 10.0
    fitted = np.array([_local_quadratic(centers, fine, k, 5, used)[2]
                       for k in range(len(centers))])
    residuals = fine-fitted
    if np.any(used):
        residual_median = np.median(residuals[used])
        robust_std = max(1.4826*np.median(np.abs(residuals[used]-residual_median)), 0.001)
        used &= np.abs(residuals) <= 5*robust_std
    if int(np.sum(used)) < 12:
        raise ValueError('Not enough valid Doppler samples to determine a position')
    return {'t_s': centers, 'f_hat_hz': fine, 'f_coarse_hz': coarse,
            'fdot_hzps': fdot, 'snr_db': snr, 'used': used}
