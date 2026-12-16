# LEO Phase 1 — Hướng dẫn giao bộ dữ liệu giữa hai nhóm 4A và 4B (Team 4A)

> **Interface 1.0**, đã được nhóm 4A và 4B thống nhất ngày 08/12/2026 (`logs/meetings/meeting-2026-12-08.md`). Dữ liệu mẫu sinh từ baseline Python L0. Sản phẩm này bám cấu trúc đúng `DSP-G4A-20261-main.zip` mà thầy cung cấp.

## 1. Đặt file vào đâu trong template?

```text
DSP-G4A-20261-main/                       # repo template của thầy
├── configs/
│   ├── project.yaml                       # cấu hình repo/phiên bản interface
│   └── baseline_L0.json                   # tham số sinh một case
├── docs/
│   ├── data-model.md                      # mô hình baseline L0
│   ├── interface.md                       # hợp đồng dữ liệu 2 nhóm
│   ├── usage.md                           # lệnh chạy
│   └── INTERTEAM_DATA_GUIDE_VI.md         # tài liệu đang đọc
├── src/
│   ├── common/
│   │   └── geometry.py                    # quỹ đạo, ECI/ECEF, WGS-84, Doppler
│   ├── data_generator/
│   │   └── generate.py                    # ⭐ GENERATOR TẠO 5 FILE
│   ├── algorithm/                          # thuật toán của từng nhóm
│   └── evaluator/
│       └── validate.py                   # kiểm tra schema / vật lý
├── scripts/
│   ├── generate_data.py                  # ⭐ LỆNH SINH DỮ LIỆU
│   └── inspect_case.py                   # xem ví dụ I/Q binary
├── data/
│   ├── baseline/
│   │   └── base_L0/                       # ⭐ DATA GENERATOR OUTPUT
│   │       ├── input/
│   │       │   ├── iq.bin                 # máy thu nhận tín hiệu có AWGN
│   │       │   ├── ephemeris.csv         # vị trí / vận tốc vệ tinh ECEF
│   │       │   └── meta.json             # thông số thuật toán được biết
│   │       ├── truth/
│   │       │   ├── ground_truth.json      # đáp án vị trí máy thu
│   │       │   └── truth_doppler.csv      # đáp án đường Doppler lý tưởng
│   │       ├── output/                    # sinh SAU KHI chạy thuật toán/evaluator
│   │       │   ├── result.json
│   │       │   ├── doppler_estimates.csv
│   │       │   ├── validation.json
│   │       │   └── metrics.json
│   │       ├── README_CASE.md            # manifest dành cho bộ dữ liệu mẫu
│   │       └── MANIFEST.json             # checksum SHA-256 từng file
│   └── tests/
│       └── iq_preview_first_24_samples.csv # xem I/Q dạng văn bản, KHÔNG là input chuẩn
└── requirements.txt
```

**Điểm quan trọng:** `src/data_generator/` chứa **code sinh data**; `data/baseline/` chứa **các file data đã sinh**. Không để `iq.bin` trong `src/` hoặc `configs/`.

## 2. Những file nào thực sự do generator tạo?

**Generator chỉ tạo 5 file:**

| Vị trí | Định dạng | Nội dung | Ai được đọc? |
|---|---|---|---|
| `input/iq.bin` | Nhị phân: `<f4` little-endian I0,Q0,I1,Q1... | I/Q có Doppler và AWGN | Algorithm |
| `input/ephemeris.csv` | CSV, header cố định | `t_s,x_m,y_m,z_m,vx_mps,vy_mps,vz_mps` | Algorithm |
| `input/meta.json` | JSON object | `fc_hz`, `fs_hz`, `num_samples`, `prior`, đơn vị... | Algorithm |
| `truth/ground_truth.json` | JSON object | `rx_lat_deg`, `rx_lon_deg`, `rx_h_m`, seed, orbit | **Chỉ evaluator** |
| `truth/truth_doppler.csv` | CSV, header cố định | `t_s,f_D_hz,f_inst_hz` | **Chỉ evaluator** |

`output/result.json`, `output/doppler_estimates.csv` do **algorithm** tạo sau khi chạy; `output/metrics.json` do **evaluator** tạo, `output/validation.json` do **validator** tạo. Chúng có sẵn trong **bộ ví dụ đầy đủ** để ba nhóm nhìn thấy cả input/output, không phải output trực tiếp của generator.

## 3. Cách sinh lại hoàn toàn bằng Python

Tại thư mục gốc `DSP-G4A-20261-main/`:

```bash
python -m pip install -r requirements.txt
python scripts/generate_data.py --validate
python scripts/inspect_case.py --count 12
python -m pytest -q
```

Đổi seed để sinh một case khác, vẫn giữ chuẩn interface:

```bash
python scripts/generate_data.py --seed 202 --case-id base_L0_seed202 --validate
```

Lệnh này tạo `data/baseline/base_L0_seed202/` thay vì ghi đè case mẫu L0. `generate.py` không cần tải TLE hoặc truy cập Internet: quỹ đạo tròn được tự tạo bằng mô hình vật lý.

## 4. Dữ liệu cụ thể đã chạy và kiểm chứng

| Tham số | Giá trị |
|---|---|
| `case_id` | `base_L0` |
| `interface_version` | `1.0` (4A và 4B thống nhất 08/12/2026) |
| Vệ tinh | 1 LEO quỹ đạo tròn, độ cao 550 km, inclination 53° |
| Máy thu | Lat 21.0285°, Lon 105.8542°, WGS-84 ellipsoidal h = 0 m (truth only) |
| Tần số phát | `fc_hz = 137500000` |
| Tần số lấy mẫu I/Q | `fs_hz = 8000` |
| SNR trong băng I/Q tại TCA | 10 dB, tương đương `C/N₀ ≈ 49.03 dB-Hz` theo quy ước này |
| Elevation mask | 10°; pass max ≈ 60° |
| Prior | Tâm prior không trùng đáp án; bán kính 50 km |
| Seed | 101 — chỉ lưu trong truth/config bên phía generator |
| Số mẫu I/Q | **3,917,975** |
| Kích thước `iq.bin` | **31,343,800 bytes ≈ 31.34 MB** |
| Khoảng thời gian IQ | 0 đến 489.74675 giây |
| Bước thời gian I/Q | 1/8000 = 0.000125 giây |
| Ephemeris | 493 dòng trạng thái ECEF, bước 1 s |
| Truth Doppler | 4.899 dòng, bước 0.1 s |
| Validator | PASS |
| Kết quả L0 ví dụ | Position error 1.971 m; Doppler RMSE 0.005816 Hz |

Dữ liệu đã được sinh lại từ Python và **SHA-256 của 5 file generator trùng khớp** với bộ trước; đây là case mô phỏng chứ không phải tín hiệu RF thu ngoài trời.

## 5. Bóc tách dữ liệu `iq.bin` (rất quan trọng khi thống nhất)

`iq.bin` KHÔNG phải ảnh, audio WAV hay CSV. Nó chứa **3,917,975 mẫu phức**, lưu dạng số thực 32-bit little-endian xen kẽ:

```text
Byte 00..03: I[0] (float32)
Byte 04..07: Q[0] (float32)
Byte 08..11: I[1] (float32)
Byte 12..15: Q[1] (float32)
...
```

Python đọc:

```python
import numpy as np
m = np.fromfile("data/baseline/base_L0/input/iq.bin", dtype="<f4").reshape(-1, 2)
iq = m[:, 0] + 1j * m[:, 1]
print(iq[:10])
```

Dùng `data/tests/iq_preview_first_24_samples.csv` để xem vài mẫu bằng Excel/Notepad. **File preview chỉ để học format**, không thay thế `iq.bin` vì thiếu gần như toàn bộ dữ liệu pass.

## 6. Metadata, thời gian, đơn vị

`meta.json` nằm trong `input/` và có `interface_version`, `case_id`, `fc_hz`, `fs_hz`, `num_samples`, `prior`, `rx_height_m`, `el_mask_deg`, `cn0_dbhz_tca`, `iq_format`, `ephemeris_frame`, `time_origin`, `doppler_sign_convention`.

- `ephemeris.csv` dùng **ECEF**: `x_m,y_m,z_m` tính bằng m; `vx_mps,vy_mps,vz_mps` bằng m/s; thời gian `t_s` bằng giây.
- `t_s = 0` là thời điểm **nhận mẫu I/Q đầu tiên**; vị trí vệ tinh có thêm dữ liệu trước `t=0` để nội suy hiệu chỉnh thời gian truyền.
- `time_origin`: `first_iq_sample_receive_time_s`.
- `doppler_sign_convention`: `approaching_positive` — vệ tinh lại gần thì Doppler dương.
- `t0_utc` trong case này chỉ là nhãn epoch mô phỏng; không được quảng bá là quỹ đạo TLE thực tế theo UTC.
- Mọi case phải có `iq.bin` đúng `num_samples * 8` byte; cột CSV/đơn vị không được đổi âm thầm.
- Thuật toán chỉ đọc `input/` và **không được dùng** các file ở `truth/`.

## 7. Gửi gì cho hai nhóm kia?

| Gói | Mục đích | Nội dung |
|---|---|---|
| **`G4A_LEO_L0_Generator_Source.zip`** | Xem và tự chạy code sinh dữ liệu | Template chuẩn + `src/`, config, lệnh chạy, docs, validator |
| **`G4A_LEO_L0_Sample_Data_Full.zip`** | Họp Agreement / minh họa hợp đồng dữ liệu | Data mẫu gồm `input/`, `truth/`, `output/` |
| **`G4A_LEO_L0_Input_Only.zip`** | Cross-test thuật toán *blind* | Chỉ có `input/`; không có tọa độ thật |

**Không chia sẻ truth của case bí mật trước khi chấm cross-test.** Gói Full chỉ dùng làm ví dụ công khai để thống nhất interface.

## 8. Những chỗ hai nhóm vẫn phải thống nhất

1. Chốt chính thức L0 model và các thông số `fc`, `fs`, AWGN, elevation mask; có cho đổi vị trí máy thu và prior theo từng case không.
2. Chốt `iq.bin` là đầu vào **bắt buộc** (giữ phần DSP ở thuật toán) hay cho phép giao thêm chuỗi Doppler `f_hat`.
3. Chốt `ephemeris.csv` (tọa độ/vận tốc, frame/time labels, truyền ánh sáng) và phiên bản schema; mọi nhóm có đọc được không.
4. Chốt output và evaluator: horizontal error, 3D error, Doppler RMSE, runtime, validation; định nghĩa điều kiện success.
5. Chốt quy trình trao dữ liệu và không làm lộ `truth/` trong chấm điểm.

> **Không nhầm lẫn:** Agreement là chuẩn chung được đề xuất; code Python là implementation của riêng Team 4A. Chỉ ghi 'đã được cả hai nhóm và thầy phê duyệt' khi thực tế có biên bản/xác nhận.
