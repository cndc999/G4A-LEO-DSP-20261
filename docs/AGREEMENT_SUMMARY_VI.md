# TÓM TẮT AGREEMENT CHO BUỔI HỌP – PROJECT 5 LEO

**Trạng thái:** BẢN ĐỀ XUẤT NHÓM 04 – CHƯA CHỐT VỚI HAI NHÓM CÒN LẠI VÀ THẦY.  
**Ngày chuẩn bị:** 08/12/2026.  
**Tài liệu chính:** `PHASE1_AGREEMENT_DRAFT.md` (có định nghĩa chính xác các trường, schema và cách đánh giá).

## A. Chúng ta phải thống nhất điều gì?

Slide 10 của thầy yêu cầu Phase 1 cùng nghiên cứu, nắm nguyên lý baseline, và ban hành Agreement có ba phần: **Baseline Data Model**, **Interface**, **Evaluator**.

### 1. Baseline Data Model: đề xuất L0

| Mục | Đề xuất nhóm 04 | Tại sao |
|---|---|---|
| Vệ tinh | 1 vệ tinh giả lập LEO, quỹ đạo tròn 550 km, nghiêng 53° | Tối giản để kiểm chứng Doppler |
| Tín hiệu | Carrier 137,5 MHz, lấy mẫu I/Q phức 8 kHz | Giữ được Doppler hai dấu |
| Pass | Góc ngẩng >= 10°, đỉnh 60°, pass phía đông | Hình học rõ và có thể tái hiện |
| Máy thu | Đứng yên, độ cao đã biết h = 0 m | Giảm số ẩn cho một pass |
| Prior | Trung tâm khu vực sai khác vị trí thật, bán kính 50 km | Giảm nhập nhằng nghiệm gương; cần công khai |
| Nhiễu | AWGN, SNR trên băng 8 kHz là 10 dB ⇔ C/N0 49,03 dB-Hz | Định nghĩa thống nhất mức nhiễu |
| L0 chưa xét | Sai số đồng hồ, sai ephemeris, ionosphere, suy hao biên độ theo khoảng cách | Để L1–L4 phát triển về sau |

**Nguyên lý:** quỹ đạo → vị trí/vận tốc ECEF → range rate → Doppler → tích phân pha → I/Q + nhiễu → FFT và de-chirp → chuỗi Doppler ước lượng → nonlinear least-squares → vị trí máy thu.

$$
 f_D(t)=-\frac{f_c}{c}\frac{d\rho(t)}{dt}, \qquad
 \rho(t)=\|r_{sat}(t)-r_{rx}\|.
$$

Doppler **dương khi vệ tinh đang tiến gần**, âm khi đang rời xa máy thu. ECI và ECEF không được trộn. Thời điểm đánh nhãn phép đo là **thời điểm thu**; mô hình quy đổi vị trí vệ tinh về thời điểm phát bằng xấp xỉ light-time.

### 2. Interface (giao diện dữ liệu chung)

```
<case>/
  input/                       # algorithm ĐƯỢC đọc
    iq.bin                     # float32 little-endian: I0,Q0,I1,Q1...
    ephemeris.csv              # t_s,x_m,y_m,z_m,vx_mps,vy_mps,vz_mps
    meta.json                  # fc, fs, prior, h, phiên bản, đơn vị...
  truth/                       # CHỈ evaluator được đọc
    ground_truth.json
    truth_doppler.csv
  output/                      # algorithm ghi
    result.json                # lat, lon, h, ECEF, clock, residual, success...
    doppler_estimates.csv      # t_s,f_hat_hz,fdot_hzps,snr_db,used
```

**Điểm cần chốt:** dùng I/Q thô hay chuỗi Doppler `f_hat`? Đề xuất nhóm 04 là **I/Q thô**, vì nếu cung cấp sẵn Doppler thì nhóm algorithm có thể bỏ qua phần DSP. Định dạng file cố định, không phụ thuộc ngôn ngữ Python/MATLAB.

### 3. Evaluator

- `horizontal_error_m`: chuẩn 2D của sai lệch East–North tại ground truth.
- `3d_error_m`: chuẩn 3D sai lệch tọa độ ECEF.
- `doppler_rmse_hz`: RMS của `f_hat` so với `f_inst` thật ở đúng thời điểm đo.
- `residual_rms_hz`, thời gian chạy, số mẫu hợp lệ, `success`.
- Trước khi chấm: kiểm tra kích thước I/Q, header CSV, unit/frame, thời gian, vùng prior, Nyquist/alias, metadata không chứa truth.

**Không được:** để thuật toán đọc `ground_truth.json` hay đường `truth_doppler.csv`. Ground truth chỉ dành cho evaluator.

## B. Bằng chứng baseline nhóm 04 đã làm được

Python L0 đã được chạy với seed 101: **1,97 m sai số ngang**, Doppler RMSE **0,00582 Hz**; validator qua; **6/6 test** qua. Đây là kết quả **một case mô phỏng**, không phải cam kết độ chính xác tổng quát. Cần chạy lại trên máy của nhóm.

File demo: `artifacts/leo_orbit_demo.html`. Chạy offline trên Chrome/Firefox, có nút play/pause, thanh tua, xoay Trái Đất và hiển thị Doppler theo thời gian. Dữ liệu từ CSV do generator Python tạo, không phải hoạt cảnh tùy ý.

## C. 8 câu cần mang vào buổi họp và ghi lại quyết định

1. Thầy đã trả lời thế nào về Python? Có điều kiện nào cần ghi vào biên bản không?
2. Ba nhóm có thống nhất 1 vệ tinh, h=550 km, i=53°, fc=137,5 MHz và fs=8 kHz không?
3. Giao **I/Q thô** hay cả I/Q và `f_hat`?
4. Máy thu có được biết **độ cao** và **prior bán kính 50 km** không? Nếu không, phải đổi bài toán và nghiệm.
5. Thống nhất quy tắc **ECEF/ECI** và **receive-time** hay chưa?
6. C/N0, thời lượng snapshot/hop và mức AWGN được định nghĩa thế nào?
7. Metric/điều kiện hợp lệ/ca lỗi/bao nhiêu seed nào là chuẩn?
8. Ai phê duyệt Agreement, lưu bằng chứng ở đâu, chốt version bao nhiêu?

**Sau khi họp:** cập nhật `PHASE1_AGREEMENT_DRAFT.md`, ghi tên nhóm/phê duyệt, tạo version chính thức (ví dụ `1.0`, chỉ khi đã được chấp thuận). Không tự đổi `0.1-draft` thành `1.0`.
