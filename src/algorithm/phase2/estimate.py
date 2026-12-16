"""Phase-2 Doppler estimation: STFT ridge -> local Doppler rate -> de-chirp FFT.

STFT = an FFT at many overlapping time windows. Dynamic programming selects
one physically smooth ridge instead of independently picking the largest peak.
The fine FFT estimates frequency after subtracting the quadratic phase term.
"""
from __future__ import annotations

import numpy as np
from scipy.signal import find_peaks, savgol_filter


def quadratic_peak(magnitude: np.ndarray, index: int) -> float:
    """Parabolic interpolation of the log-magnitude spectrum around its peak."""
    k = int(np.clip(index, 1, len(magnitude)-2))
    y = np.log(np.maximum(magnitude[k-1:k+2], 1e-15))
    curvature = y[0] - 2*y[1] + y[2]
    return float(np.clip(0.5*(y[0]-y[2]) / (curvature + 1e-15), -0.5, 0.5))


def stft_peak_candidates(iq: np.ndarray, fs: float, *,
                         window_s: float = 0.128, hop_s: float = 0.25,
                         nfft: int = 4096, n_candidates: int = 10
                         ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Extract up to `n_candidates` separated spectral peaks per STFT frame.

    Returns frame centers, candidate frequencies (Hz), contrast scores (dB)
    and the median noise level of the magnitude spectrum.
    """
    count = int(round(window_s*fs))
    half_fine_s = 0.25
    t_last = (len(iq)-1)/fs
    times = np.arange(half_fine_s, t_last-half_fine_s+1e-7, hop_s)
    taper = np.hanning(count)
    hz_per_bin = fs/nfft
    frequencies = np.fft.fftshift(np.fft.fftfreq(nfft, d=1/fs))
    candidates_hz = np.empty((len(times), n_candidates), dtype=float)
    contrast_db = np.empty_like(candidates_hz)
    medians = np.empty(len(times))
    exclusion_bins = max(3, int(round(12.0/hz_per_bin)))

    for frame_idx, tc in enumerate(times):
        first = int(round(tc*fs - (count-1)/2))
        frame = iq[first:first+count] * taper
        amplitude = np.abs(np.fft.fftshift(np.fft.fft(frame, n=nfft)))
        med = float(np.median(amplitude)) + 1e-15
        medians[frame_idx] = med

        # Select separated maxima, not several adjacent bins of one spectral lobe.
        local_peaks, _ = find_peaks(amplitude, distance=exclusion_bins)
        strongest = local_peaks[np.argsort(amplitude[local_peaks])[-n_candidates:][::-1]]
        strongest = np.pad(strongest, (0, n_candidates-len(strongest)), mode="edge")
        for j, bin_idx in enumerate(strongest):
            delta = quadratic_peak(amplitude, int(bin_idx))
            candidates_hz[frame_idx, j] = frequencies[bin_idx] + delta*hz_per_bin
            contrast_db[frame_idx, j] = 20*np.log10(amplitude[bin_idx]/med)

    return times, candidates_hz, contrast_db, medians


def track_doppler_ridge(times: np.ndarray, peak_hz: np.ndarray,
                        contrast_db: np.ndarray,
                        max_rate_hzps: float = 100.0) -> tuple[np.ndarray, np.ndarray]:
    """Viterbi-like dynamic programming with a smooth-frequency prior.

    Transition cost: 2*(delta_frequency/(max_rate*dt))^2.
    Emission reward: spectral peak contrast, scaled to keep units comparable.
    No true Doppler values or receiver location are used.
    """
    n_frames, n_peaks = peak_hz.shape
    score = np.empty((n_frames, n_peaks))
    previous = np.zeros((n_frames, n_peaks), dtype=int)
    score[0] = contrast_db[0]/10.0

    for frame in range(1, n_frames):
        dt = times[frame] - times[frame-1]
        freq_step = peak_hz[frame, :, None] - peak_hz[frame-1, None, :]
        transition = 2.0*(freq_step/(max_rate_hzps*dt))**2
        total = score[frame-1, None, :] - transition
        previous[frame] = np.argmax(total, axis=1)
        score[frame] = total[np.arange(n_peaks), previous[frame]] + contrast_db[frame]/10.0

    path = np.empty(n_frames, dtype=int)
    path[-1] = int(np.argmax(score[-1]))
    for frame in range(n_frames-2, -1, -1):
        path[frame] = previous[frame+1, path[frame+1]]
    row = np.arange(n_frames)
    return peak_hz[row, path], contrast_db[row, path]


def estimate_doppler_phase2(iq: np.ndarray, fs: float) -> dict:
    """Estimate receiver baseband instantaneous frequency once per second.

    The public interface still calls the estimates `f_hat_hz` for compatibility;
    at L2/L4 these values contain clock and ionosphere frequency components.
    """
    times, peaks, contrasts, _ = stft_peak_candidates(iq, fs)
    coarse_track, track_quality = track_doppler_ridge(times, peaks, contrasts)

    # Smooth ridge: derivative of a local cubic fit provides the de-chirp rate.
    rate_track = savgol_filter(coarse_track, window_length=21, polyorder=3,
                               deriv=1, delta=times[1]-times[0])
    sample_idx = np.arange(0, len(times), 4)
    centers = times[sample_idx]
    coarse = coarse_track[sample_idx]
    fdot = rate_track[sample_idx]
    quality = track_quality[sample_idx]

    fine_count = int(round(0.5*fs))
    tau = (np.arange(fine_count)-(fine_count-1)/2) / fs
    taper = np.hanning(fine_count)
    nfft_fine = 65536
    f_axis = np.fft.fftshift(np.fft.fftfreq(nfft_fine, d=1/fs))
    refined = np.empty(len(centers))
    fine_contrast = np.empty(len(centers))

    for k, tc in enumerate(centers):
        first = int(round(tc*fs-(fine_count-1)/2))
        segment = iq[first:first+fine_count]
        dechirped = segment*taper*np.exp(-1j*np.pi*fdot[k]*tau**2)
        spectrum = np.abs(np.fft.fftshift(np.fft.fft(dechirped, nfft_fine)))
        band = np.flatnonzero(np.abs(f_axis-coarse[k]) <= 16.0)
        peak_idx = int(band[np.argmax(spectrum[band])])
        refined[k] = f_axis[peak_idx] + quadratic_peak(spectrum, peak_idx)*fs/nfft_fine
        fine_contrast[k] = 20*np.log10(spectrum[peak_idx]/(np.median(spectrum)+1e-15))

    # Local polynomial rejects isolated mistakes without assuming any truth data.
    local_fit = savgol_filter(refined, window_length=11, polyorder=3)
    errors = refined-local_fit
    mad = np.median(np.abs(errors-np.median(errors)))
    threshold = max(0.3, 6*1.4826*mad)
    used = (fine_contrast > 8.0) & (np.abs(errors) < threshold)

    # Scores are *not* calibrated sigma_f; keep the term 'quality', not 'SNR'.
    quality_weight = np.clip(fine_contrast/30.0, 0.5, 1.5)
    return {
        "t_s": centers, "f_hat_hz": refined, "f_coarse_hz": coarse,
        "fdot_hzps": fdot, "snr_db": fine_contrast,
        "quality": quality_weight, "stft_peak_db": quality,
        "used": used,
    }
