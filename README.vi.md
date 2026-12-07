# Kaggle ops

Chạy `kaggle` CLI chính thức dưới nhiều tài khoản Kaggle, kèm vài helper nhỏ để đẩy code lên kernel
Kaggle. [English](README.md)

- `bin/kg`: chọn tài khoản cho từng lệnh (khoảng 30 dòng bash).
- `kaggle_ops/build_notebook.py`: biến file local thành kernel (`.ipynb` + `kernel-metadata.json`).
- `kaggle_ops/check_sources.py`: tìm module local bị quên nhúng, trước khi tốn giờ GPU.
- `kaggle_ops/fetch_output.py`: tải output kernel qua REST API khi `kernels output` bị lỗi.
- `kaggle_ops/watch.py`: theo dõi trạng thái kernel và nhắn cho session Claude Code khi kết thúc.
- `kaggle_ops/cells.py`: cell notebook tìm thư mục dataset đã mount (Kaggle từng đổi đường dẫn mount).

Cần Python 3.9+, `pip install kaggle`, và `curl` (chỉ cho `fetch_output.py`).

## 1. Mỗi tài khoản một legacy API token

1. Đăng nhập kaggle.com bằng tài khoản đó. Vào **Settings → API**, bấm **Create Legacy API Token**.
   Trình duyệt tải về `kaggle.json` chứa `{"username": "...", "key": "..."}`.
2. Đặt vào một thư mục riêng, tên tuỳ ý:
   ```bash
   mkdir -p ~/.kaggle-accounts/acc1
   mv ~/Downloads/kaggle.json ~/.kaggle-accounts/acc1/
   chmod 600 ~/.kaggle-accounts/acc1/kaggle.json
   ```
3. Lặp lại cho từng tài khoản (`acc2`, `acc3`, ...), rồi kiểm tra:
   ```bash
   bin/kg --list                  # tên account -> username Kaggle (không in key)
   bin/kg acc1 config view
   ```

**Cơ chế.** `kaggle` CLI tìm `kaggle.json` trong thư mục chỉ bởi biến môi trường `KAGGLE_CONFIG_DIR`
(mặc định `~/.kaggle`). `kg acc1 ...` đặt biến này thành `~/.kaggle-accounts/acc1` chỉ cho đúng tiến
trình đó rồi chạy `kaggle ...`. Không ghi gì vào `~/.kaggle`, và hai tài khoản chạy cùng lúc không
dùng chung file credential.

**Vì sao legacy token mà không phải OAuth.** Đăng nhập OAuth lưu token ở `~/.kaggle/credentials.json`,
đường dẫn CLI viết cứng trong code (đã kiểm tra trên source gói đã cài, 2026-12), không đổi được theo
từng lệnh, nên chỉ hỗ trợ một tài khoản. Đường `kaggle.json` kiểu legacy thì đổi được.

Không commit `kaggle.json`; `.gitignore` của repo đã loại nó. Đặt `KAGGLE_ACCOUNTS_DIR` nếu muốn dùng
thư mục gốc khác `~/.kaggle-accounts`.

## 2. Dùng cùng kaggle-cli

```bash
bin/kg acc1 kernels status me/my-job        # mọi lệnh kaggle: kg <account> <args>
bin/kg --all quota                          # cùng lệnh trên mọi account (nếu CLI có `quota`)
```

Quy trình thường dùng (xem `examples/hello`):

```bash
python -m kaggle_ops.check_sources examples/hello/train.py            # có thiếu file nào không?
python -m kaggle_ops.build_notebook --user <username-acc1> --slug hello-job \
    --files examples/hello/train.py --run "python train.py" --gpu --out build/hello-job
bin/kg acc1 kernels push -p build/hello-job
bin/kg acc1 kernels status <username-acc1>/hello-job                  # chờ COMPLETE
bin/kg acc1 kernels output <username-acc1>/hello-job -p out/
```

Lệnh khác hay dùng: `datasets create -p DIR -r zip`, `datasets version -p DIR -m "msg" -r zip`,
`datasets status OWNER/SLUG`, `kernels output OWNER/SLUG/<version>` (version cũ).

Builder nhúng từng file bằng `%%writefile`, vì kernel không có internet và không có git. File được
ghi phẳng theo tên. Metadata đặt `enable_internet: false`, kernel private, và T4 khi có `--gpu`.

### Theo dõi một lần chạy và báo cho Claude Code

```bash
python -m kaggle_ops.watch --account acc1 --kernel <user>/hello-job --session <claude-session-id>
```

Lệnh hỏi `kaggle kernels status` (mặc định mỗi 5 phút). Khi COMPLETE / ERROR / CANCEL_ACKNOWLEDGED, nó chạy
`claude -p --resume <session-id> "<tin nhắn>"`, tức là thêm tin nhắn vào session trên đĩa. Terminal đang mở
session đó không hiển thị ngay. Tìm session id bằng `claude --resume` hoặc trong `~/.claude/projects/`.
Regex trạng thái chưa kiểm chứng với output thật của CLI; hãy chạy `kaggle kernels status` một lần để kiểm tra trước.

## 3. Giới hạn và môi trường Kaggle (đo được 2025-11 đến 2026-12; Kaggle có thể đổi)

**Quota GPU**
- Khoảng 30 giờ GPU mỗi tuần mỗi tài khoản; lần đo của chúng tôi reset lúc 00:00 UTC. Xem bằng `kaggle quota`.
- Kernel bị tính theo thời gian đồng hồ một lần, không theo từng GPU. Đo 2026-11-18: job 15,9 nghìn giây
  trên kernel dual-T4 bị trừ 4,6 giờ. Hai job chung một kernel (mỗi job một GPU) chỉ bị tính một lần,
  nên ghép hai job có độ dài gần nhau.
- Session bị huỷ sau khoảng 11 giờ (`CANCEL_ACKNOWLEDGED`) bất kể script. Phải lưu checkpoint và resume qua các session.

**Đĩa, mạng, mount**
- `/kaggle/working` khoảng 20 GB. Không `copytree` thư mục output lớn trong kernel (đĩa dùng gấp đôi); dùng `shutil.move`.
- Mặc định không có internet. Thứ gì không nằm trong file của bạn phải đến từ dataset đã mount; Kaggle
  không có sẵn mọi dataset đúng định dạng thư viện cần.
- Từ 2026-11-28, dataset riêng mount lồng: `/kaggle/input/datasets/<owner>/<slug>/`, không còn
  `/kaggle/input/<slug>`. Hai kernel độc lập cùng lỗi "dataset not mounted" trong một ngày. Tìm thư mục
  theo tên ở mọi độ sâu (`kaggle_ops/cells.py`).
- Kaggle giải nén archive đã upload. Dataset có đúng một thư mục con thì thư mục đó bị làm phẳng và mất
  tên; từ hai thư mục con trở lên thì giữ tên.
- Kaggle từ chối dataset rỗng: đặt ít nhất một file giả vào mỗi thư mục cần.
- Kernel không đọc được output của session trước qua `kernel_sources`. Muốn resume, upload checkpoint thành dataset rồi mount.

**Hành vi của CLI**
- `kernels output` tải tối đa 200 file mỗi lần gọi. Dùng `--file-pattern` để tải từng phần.
- CLI không đọc được log hay output khi kernel còn `RUNNING`. Xem trên panel Logs của web.
- `kernels push` không dừng version đang chạy; hai version chạy song song và tranh GPU.
- Không có `kernels stop`. `kernels delete OWNER/SLUG -y` dừng ngay nhưng xoá luôn kernel cùng lịch sử
  version. Nút Stop trên web giữ lại kernel.
- Slug kernel và slug dataset của cùng một owner không được trùng: push kernel có `id` trùng slug
  dataset bị `409 Conflict`. Thêm hậu tố cho kernel (`-cloak`, `-run`).
- `datasets create -r zip` dựng file zip trong thư mục tạm của Python (`/tmp`). Dataset vài GB có thể
  làm đầy tmpfs nhỏ và giết tiến trình upload; đặt `TMPDIR` sang ổ đĩa thật cho lệnh đó.
- Ngày 2026-12-03, CLI 2.2.x (kagglesdk 0.1.38) bị 404 ở `kernels output/status/list` trong khi
  endpoint REST vẫn chạy. `kaggle_ops/fetch_output.py` là workaround; kiểm tra CLI đã sửa chưa trước.

## Dùng có trách nhiệm

Chỉ dùng tài khoản của chính bạn, do người thật tạo và đăng nhập. Điều khoản sử dụng của Kaggle quy
định về tài khoản và quota; hãy đọc trước khi chia một khối lượng việc ra nhiều tài khoản, và không
dùng repo này để lách giới hạn mà điều khoản cấm. Dự án không liên kết với Kaggle.

## Giấy phép

MIT
