# Phase 2: baseline và MAP/GLS so sánh theo các metric của Agreement §6

Ngày chạy: 2026-12-18. Mọi số trong file này lấy từ một lần chạy thật:

- **Dữ liệu thô:** `artifacts/phase2_map_mc6_2026-12-18.csv`, 200 dòng = 100 case × 2 thuật toán.
- **Script sinh dữ liệu:** `scripts/run_map_benchmark.py --per-level 20`.
- **Script thống kê:** `scripts/analyze_map_benchmark.py`.

## 1. Thiết lập

- **Bộ case:** toàn bộ 100 kịch bản trong `organizer_private/challenge_100_configs.json`, 20 case mỗi level L0–L4. Generator là bản hiện tại: C/N0 theo agreement, clock TCXO ở L2, lệch ephemeris RIC ở L3, mô hình tầng điện ly lệch mô hình của solver ở L4.
- **Hai thuật toán so sánh**, chạy trên cùng một file IQ cho mỗi case, tức là dữ liệu bắt cặp:
  - `baseline`: FFT + de-chirp, LS.
  - `phase2`: STFT ridge + MAP/GLS, có chọn mô hình bằng BIC.
- **Metric:** các metric ở Agreement §6, do `src/evaluator/evaluate.py` tính:
  1. `position_error_horizontal_m`
  2. `position_error_3d_m`
  3. `doppler_rmse_hz`
  4. `residual_rms_hz`
  5. `runtime_s`
  6. `success` cùng `n_used/n_total` (độ phủ)
- **Kiểm định:** mỗi level có 20 cặp (MAP, baseline) trên cùng case. Có 4 đại lượng:
  - **Wilcoxon signed-rank** hai phía trên các cặp, vì không giả định phân phối chuẩn.
  - **Bootstrap 95% CI** của median hiệu `MAP − baseline`, 5000 lần lấy mẫu. CI nằm hẳn bên âm nghĩa là MAP tốt hơn với các metric càng nhỏ càng tốt.
  - **Win rate:** tỉ lệ case có MAP < baseline.
  - **Hiệu chỉnh đa kiểm định:** có 5 level. Ngưỡng Bonferroni cho mỗi metric là 0.05/5 = 0.01.

## 2. Metric 6: success và độ phủ

| Level | success baseline | success MAP | n_used/n_total baseline | n_used/n_total MAP |
|---|---|---|---|---|
| L0 | 20/20 | 20/20 | 1.000 | 1.000 |
| L1 | 20/20 | 20/20 | 0.997 | 1.000 |
| L2 | 20/20 | 20/20 | 1.000 | 1.000 |
| L3 | 20/20 | 20/20 | 1.000 | 1.000 |
| L4 | 20/20 | 20/20 | 1.000 | 1.000 |

Cả hai thuật toán không fail case nào, kể cả ở L1 với C/N0 33 dB-Hz. Vì vậy metric này không phân biệt được hai thuật toán.

## 3. Metric 1–2: sai số vị trí

Sai số ngang và sai số 3D **trùng nhau ở mọi case**. Lý do là agreement cho biết độ cao máy thu (h = 0) và cả hai solver đều cố định độ cao. Sai số Up chỉ cỡ 1e-7 m, nên metric 2 không mang thêm thông tin. Bảng dưới áp dụng cho cả hai metric.

| Level | Baseline mean / median / P95 (m) | MAP mean / median / P95 (m) | Win rate MAP | Wilcoxon p | Median hiệu [CI95] (m) |
|---|---|---|---|---|---|
| L0 | 1.25 / 1.29 / 2.14 | 1.31 / 1.29 / 2.00 | 0.50 | 0.39 | +0.04 [−0.08, +0.30] |
| L1 | 4.28 / 2.92 / 12.7 | 3.93 / 2.73 / 8.80 | 0.50 | 0.70 | −0.00 [−1.57, +0.52] |
| L2 | 243 / 177 / 510 | 204 / 133 / 444 | 0.75 | 0.015 | −23 [−91, −5.6] |
| L3 | 711 / 633 / 1239 | 705 / 690 / 1249 | 0.40 | 0.96 | +0.8 [−24, +16] |
| L4 | 2080 / 1936 / 3274 | 830 / 867 / 1433 | **0.95** | **3.8e-6** | **−1154 [−1840, −401]** |

Đọc bảng theo từng level:

- **L4: MAP tốt hơn baseline có ý nghĩa thống kê.**
  - MAP thắng 19/20 case. p = 3.8e-6, vẫn đạt sau Bonferroni.
  - CI của median hiệu nằm hẳn bên âm. Sai số trung bình giảm khoảng 60%, từ 2080 m xuống 830 m.
  - Cơ chế: BIC chọn mô hình iono ở 16/20 case. VTEC ước lượng bám giá trị thật hiệu dụng; ví dụ g4a_090: 45.7 so với 45.7 TECU, g4a_091: 14.9 so với 15.4.
  - 4 case BIC không chọn iono (082, 083, 092, 096) có VTEC thật thấp (9.9–29 TECU). Đó cũng là nhóm có sai số cao nhất của MAP, ví dụ 096: 2066 m.
- **L2: MAP tốt hơn ở mức gợi ý, chưa đủ chặt.**
  - MAP thắng 15/20 case, p = 0.015, CI của median hiệu nằm bên âm (−91 đến −5.6 m).
  - p không qua ngưỡng Bonferroni 0.01. Với 20 case, chỉ nên nói "có xu hướng tốt hơn khoảng 20–25 m". Không nên nói "chứng minh".
  - Sàn khoảng 130–180 m khớp với CRB khi có clock TCXO (~146 / 115 m E/N, ở report trước). Phần lớn sai số đến từ clock wander, thuật toán nào cũng không loại bỏ được.
- **L0, L1: không khác biệt** (p 0.39 và 0.70, CI chứa 0). Đây là kết quả mong đợi: khi chỉ có nhiễu trắng, LS baseline đã gần tối ưu, và MAP thu về cùng mô hình. BIC chọn mô hình đơn giản ở 19/20 case L0 và 20/20 case L1.
- **L3: không khác biệt** (p 0.96). Lệch ephemeris along-track tương quan khoảng 1.00 với vị trí (CRB), nên không thuật toán một pass nào ước lượng được nó. Ở level này MAP chỉ cải thiện covariance báo cáo (mục 6), không cải thiện vị trí.

## 4. Metric 3: `doppler_rmse_hz`

| Level | Baseline median (Hz) | MAP median (Hz) | Wilcoxon p |
|---|---|---|---|
| L0 | 0.00597 | 0.00597 | 0.35 |
| L1 | 0.0292 | 0.0292 | 0.55 |
| L2 | 0.0216 | 0.0216 | 0.053 |
| L3 | 0.0218 | 0.0218 | 0.93 |
| L4 | 0.0214 | 0.0214 | 0.43 |

Hai thuật toán cho Doppler RMSE trùng nhau đến chữ số thứ 6, vì tầng ước lượng tần số gần như giống nhau. MAP chỉ thay tầng giải vị trí. Metric này chứng minh tầng DSP chạy đúng: L0 ≈ 0.006 Hz, và tăng khi C/N0 giảm ở L1. Nó không dùng để so sánh hai thuật toán được.

## 5. Metric 4: `residual_rms_hz` (cần đọc cẩn thận)

| Level | Baseline median (Hz) | MAP median (Hz) | Win rate MAP | Wilcoxon p |
|---|---|---|---|---|
| L0 | 0.00594 | 0.00598 | 0.00 | 1.9e-6 |
| L1 | 0.0291 | 0.0291 | 0.15 | 0.0012 |
| L2 | 0.152 | 0.274 | 0.00 | 1.9e-6 |
| L3 | 0.148 | 0.221 | 0.00 | 1.9e-6 |
| L4 | 0.316 | 0.231 | 0.60 | 0.62 |

Theo metric này, MAP **thua có ý nghĩa** ở L0–L3. Nhưng thua là do cách định nghĩa, không phải do thuật toán kém:

- Baseline là LS thường nên **cực tiểu hoá đúng đại lượng này**, tức RMS phần dư không trọng số. Không ước lượng nào khác cho RMS phần dư không trọng số thấp hơn được.
- MAP/GLS cực tiểu hoá phần dư **đã làm trắng** theo covariance clock random-walk. Khi có clock wander (L2–L4), MAP cố ý không bẻ đường cong để khớp từng đoạn trôi của clock. Phần dư không trọng số vì thế lớn hơn, nhưng vị trí lại đúng hơn: ở L2, residual cao hơn khoảng 0.12 Hz trong khi sai số vị trí thấp hơn 23 m.
- Ở L4 thì ngược lại. Mô hình baseline thiếu thành phần iono nên phần dư lớn, còn MAP có thêm tham số VTEC nên khớp tốt hơn.

Kết luận cho phần này: `residual_rms_hz` là metric chẩn đoán độ khớp mô hình, không phải metric độ chính xác. Không dùng nó để xếp hạng thuật toán. Nên ghi rõ điểm này khi trình bày với 4B và giảng viên.

## 6. Metric 5: `runtime_s`

| Level | Baseline median (s) | MAP median (s) |
|---|---|---|
| L0–L4 | 2.11–2.23 | 4.86–5.20 |

MAP chậm hơn khoảng 2.7–3.0 s mỗi case (p = 1.9e-6 ở mọi level), vì phải fit 4 mô hình × 2 điểm khởi tạo (prior và gương). Tổng vẫn khoảng 5 s cho một pass 7–8 phút, chấp nhận được.

## 7. Bổ sung ngoài §6: covariance có trung thực không (NEES)

NEES trung bình của MAP, kỳ vọng ≈ 2 cho 2 bậc tự do E/N:

| Level | NEES formal | NEES consider (có ephemeris) |
|---|---|---|
| L0 | 8.5 | ~0 |
| L1 | 4.1 | ~0 |
| L2 | 2.0 | 0.17 |
| L3 | 94.5 | 0.99 |
| L4 | 138.7 | 2.23 |

- **L2:** covariance formal trung thực (NEES ≈ 2).
- **L3–L4:** chỉ covariance "consider", tức có tính sai số ephemeris, là trung thực. Covariance formal ở đây lạc quan khoảng 50–70 lần.
- **L0–L1:** formal hơi lạc quan (4–8.5) vì còn sàn sai số khoảng 1 m chưa rõ nguyên nhân (mục 8). Covariance consider thì quá bảo thủ.

Baseline không xuất covariance, nên không so sánh được ở mục này.

## 8. Kết luận dùng cho bảo vệ

1. Theo các metric độ chính xác của §6 (1–2), MAP **tốt hơn baseline có ý nghĩa thống kê ở L4**: 19/20 case thắng, p = 3.8e-6, sai số giảm khoảng 1.15 km (median hiệu). Ở **L2** MAP **có xu hướng tốt hơn** (p = 0.015, chưa qua Bonferroni). Ở **L0, L1, L3** MAP **không thua** (không có khác biệt có ý nghĩa).
2. Metric 3 và metric 6 bằng nhau giữa hai thuật toán. Metric 5 MAP chậm hơn khoảng 3 s. Metric 4 MAP thua theo định nghĩa (mục 5).
3. **Giới hạn cần nói thật:**
   - Mỗi level chỉ có 20 case, và dữ liệu đều do generator của nhóm sinh ra. Generator L4 cố ý lệch mô hình so với solver, nhưng vẫn là "dữ liệu nhà". Cần kiểm lại trên data challenge của 4B.
   - Có sàn khoảng 1 m ở L0 cho cả hai thuật toán mà nhóm chưa giải thích được.
   - Ở L4, BIC bỏ sót iono khi VTEC thấp (4/20 case), và đây là nhóm có sai số MAP lớn nhất.
   - Metric 1 và 2 trùng nhau vì độ cao được cho trước. Có thể đề xuất với 4B bỏ metric 3D hoặc ghi chú rõ.

## 9. Cách tái lập

```powershell
python scripts/run_map_benchmark.py --work-dir <thư mục tạm> --per-level 20 --out artifacts/phase2_map_mc6_2026-12-18.csv
python scripts/analyze_map_benchmark.py artifacts/phase2_map_mc6_2026-12-18.csv
```

Benchmark sinh khoảng 3 GB IQ trong thư mục tạm và chạy khoảng 20 phút trên máy của nhóm (ước lượng từ lần chạy này).
