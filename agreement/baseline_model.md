# Baseline data model 

## 1. Tham số đã chốt

| Tham số | Ký hiệu | Giá trị baseline | Ghi chú |
|---|---|---|---|
| Tần số sóng mang | `f_c` | 137,5 MHz | VHF, kiểu Orbcomm |
| Tần số lấy mẫu | `fs` | 8 kHz, mẫu **phức** (I/Q) | Đủ chứa ±3,16 kHz Doppler, biên 845 Hz |
| Quỹ đạo | — | tròn, `e = 0`, độ cao 550 km, `i = 53°` | Kepler thuần, chưa có J2 |
| Góc ngẩng tối thiểu | `el_mask` | 10° | Bỏ mẫu dưới 10° |
| Máy thu | `r_rx` | đứng yên, `h = 0`, Hà Nội (21,03°N; 105,85°E) | Baseline không xét chuyển động |
| Cường độ tín hiệu tại TCA | `C/N0` | **49,03 dB-Hz** | Tương đương SNR 10 dB trên toàn băng `fs` — xem `docs/snr_definition.md` |
| Độ dài snapshot | `T_snap` | 20 ms (160 mẫu) | Đề xuất, chưa chốt với hai nhóm |
| Bước snapshot | `hop` | 1 s | Đề xuất, chưa chốt với hai nhóm |
| Sai lệch dao động máy thu | `δf` | 0 ở L0; ±2 ppm (≈ ±275 Hz) từ L2 | L0 là mức baseline |
| Hệ toạ độ | — | ECEF cho vị trí, geodetic WGS-84 để báo cáo | Trái Đất cầu ở L0, WGS-84 từ mức nâng cao |

## 2. Mô hình tín hiệu và nhiễu 
```
x[n] = A · exp(j·φ[n]) + w[n],        φ[n] = 2π · Σ f_inst[k] / fs
f_inst(t) = f_D(t) + δf,             f_D(t) = −(f_c/c) · u(t)·v_sat(t)
```

Nhiễu sinh từ `C/N0`, không phải từ "SNR" trần:

```
N0     = A^2 / 10^(C/N0/10)     % mật độ phổ công suất nhiễu một phía [W/Hz]
sigma2 = N0 * fs                % phương sai của một mẫu phức
w[n]   = sqrt(sigma2/2) · (randn + j·randn)
```

Quy ước đi kèm: mẫu **phức**, `N0` là PSD **một phía**, công suất
nhiễu trong băng Nyquist của mẫu phức bằng `N0·fs`. Với quy ước này:

```
SNR_band[dB] = C/N0[dB-Hz] − 10·log10(fs)
```

## 3. Các đại lượng suy ra 
| Đại lượng | Giá trị | Công thức |
|---|---|---|
| Vận tốc quỹ đạo | 7,589 km/s | `v = sqrt(mu/a)` |
| Chu kỳ quỹ đạo | 95,5 phút | `T = 2π·sqrt(a³/mu)` |
| Hệ số Doppler | 0,4587 Hz trên 1 m/s range rate | `f_c/c` |
| `|f_D|` cực đại (tại `el = 10°`) | **3,155 kHz** | `(f_c/c)·v·(Re·cos el / a)` |
| Biên an toàn tới `fs/2 = 4 kHz` | 845 Hz (còn 570 Hz khi có `δf` ±275 Hz) | — |
| Doppler rate cực đại (pass qua đỉnh) | ≈ 48 Hz/s | `(f_c/c)·v²/h` |
| Cửa sổ FFT tối đa | ≈ 0,14 s | `T < 1/sqrt(f_D_dot)` |
| CRB `σ_f`, `T = 20 ms` | 0,49 Hz | `sqrt(6/((2π)²·(C/N0)·T³))` |
| CRB `σ_f`, `T = 50 ms` | 0,12 Hz | nt |
| CRB `σ_f`, `T = 100 ms` | 0,044 Hz | nt |


## 4. Ranh giới metadata / ground truth

| File | Nội dung | Thuật toán được đọc? |
|---|---|---|
| `meta.json` | `f_c`, `fs`, `C/N0` (hoặc `SNR`), ephemeris, `el_mask`, hệ toạ độ, đơn vị, `error_level`, `interface_version`, seed | Có |
| `meas.csv` / `.mat` | `t` (nhãn thời điểm thu), mẫu I/Q hoặc `f_hat`, ID vệ tinh | Có |
| `ground_truth.json` | vị trí thật, `δf` thật, độ lệch RIC, VTEC, `k_top`, seed | **Không** |

## 5. Còn mở 

- Định nghĩa SNR: đề xuất chốt `C/N0 = 49,03 dB-Hz`, phân tích ở `docs/snr_definition.md`.
- **Hình học pass:** generator đang dùng `el_max = 60°`, `pass_side = 'east'`. Chưa chốt với
  hai nhóm, nhưng phải chốt vì DOP phụ thuộc rất mạnh vào `el_max` (pass 20° và pass 80°
  cho sai số vị trí khác nhau hàng lần). Nếu chốt, ghi vào bảng tham số ở mục 1.
- `T_snap`, `hop`, và việc giao **I/Q thô** hay **chuỗi `f_hat`** — quyết định lớn nhất,
  quyết định phần DSP nằm ở nhóm nào.
- `k_top` (phần TEC dưới vệ tinh) và giá trị `h0`, `h-2` của TCXO: đang là giả định.
- Có được dùng TLE thật + SGP4 (cần toolbox ngoài base Matlab) hay không.
- Nhãn thời gian là thời điểm **thu** hay **phát** (light-time).

