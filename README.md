# tempo-cli

CLI nhỏ để xem giờ được book, giờ đã log trên **Tempo Timesheets (Jira Cloud)** và log giờ từ terminal. Dùng được riêng lẻ, hoặc làm một mảnh trong bộ tool/skill của Claude Code.

- Gọi Tempo REST API v4 (`https://api.tempo.io/4`) bằng **Tempo API token** cá nhân.
- **Chỉ làm việc với Tempo.** Tempo chỉ biết issue **id dạng số** (`74929`), không biết key (`DMAGENTOBE-8`) hay tên issue; việc đổi id ↔ key là của Jira (ví dụ connector Jira của Claude), không thuộc tool này.
- Một file Python 3.8+, chỉ dùng thư viện chuẩn, không phải `pip install` gì.
- Chỉ chạy khi được gọi: không daemon, không chạy ngầm.

---

## Cài đặt

```bash
git clone <url-repo> ~/tempo-cli
chmod 755 ~/tempo-cli/tempo
mkdir -p ~/.local/bin
ln -s ~/tempo-cli/tempo ~/.local/bin/tempo   # ~/.local/bin phải nằm trong PATH
tempo --version
```

> Shebang là `#!/usr/bin/python3 -I`. Nếu `python3` nằm chỗ khác thì chạy `python3 -I ~/tempo-cli/tempo ...`.

## Tạo token

Jira → **Tempo → Settings → API Integration → New Token** → **Custom Access**, chỉ tick:

| Quyền | Dùng cho |
|---|---|
| View plans | `tempo plans`, `tempo day` |
| View worklogs | `tempo worklogs`, `tempo day`, kiểm tra trước khi log |
| View accounts | `tempo accounts` |
| Manage worklogs | `tempo log` (chỉ khi muốn log giờ từ CLI) |

Chọn thời hạn ngắn (ví dụ 90 ngày). Thiếu quyền thì lệnh báo `HTTP 403 ... token thiếu quyền (scope)`.

## Đăng nhập

Chạy **trong terminal của bạn**, không nhờ AI chạy hộ:

```bash
tempo login
```

| Câu hỏi | Nhập |
|---|---|
| Tempo API token | Dán token (gõ ẩn). Đã có token cũ thì Enter để giữ |
| Jira accountId | Jira → avatar → **Profile**, phần cuối URL `…/people/<accountId>` (dán cả URL cũng được). Tempo không có API "tôi là ai" nên phải nhập một lần |

Script gọi thử API, đúng thì mới lưu vào `~/.config/tempo/` (thư mục `700`): `token` (`600`) và `config.json` (URL + accountId).

Data center khác (EU/US) thì dùng `tempo login --url https://api.eu.tempo.io/4`.

## Các lệnh

Khoảng ngày (cho `plans`, `worklogs`): `--date D` | `--week` | `--from D --to D`, với `D` là `today`, `yesterday` hoặc `YYYY-MM-DD`. Mặc định hôm nay, tối đa 62 ngày.

Mọi lệnh có `--json` (xem [Dùng trong script / AI](#dùng-trong-script--ai)); `day`, `plans`, `worklogs` có thêm `--raw` để in dữ liệu gốc từ Tempo API khi cần debug.

### Đọc

| Lệnh | Tác dụng |
|---|---|
| `tempo me` | Kiểm tra token, accountId, số giờ đã log hôm nay |
| `tempo day [D]` | Một ngày: giờ cần làm, giờ được book, giờ đã log, còn thiếu |
| `tempo plans [khoảng]` | Giờ được book theo ngày (đã tính plan lặp hàng tuần) |
| `tempo worklogs [khoảng]` | Worklog theo ngày: giờ bắt đầu, thời lượng, issue id, Log type, mô tả |
| `tempo attrs` | Các trường của worklog (Log type, OT Type) và giá trị hợp lệ |
| `tempo accounts [--q chuỗi]` | Danh sách Tempo account |

```text
$ tempo day
# 2026-11-16 (Mon) — cần 7h45m · book 2h45m · đã log 5m · còn 7h40m

Được book:
  2h45m   09:00  issue 78879

Đã log:
  08:00  5m      issue 74929    [Làm task] #150656  Test tempo-cli
```

### Ghi: log giờ

```bash
tempo log <issue_id> <thời lượng> --desc "<mô tả>" [--type "Làm task"] [--ot OT-CS] [--date D] [--start HH:MM] [--dry-run]
```

Tương ứng với form **Log Time** trên Tempo:

| Form | Tham số |
|---|---|
| Work item | `issue_id` dạng số (bắt buộc) |
| Date | `--date` (mặc định hôm nay) |
| Time spent | `2h`, `30m`, `1h30m`, `1.5h` (bắt buộc) |
| Start time | `--start HH:MM`; bỏ trống = ngay sau worklog cuối trong ngày, chưa có thì `08:00` |
| Description | `--desc` (bắt buộc) |
| Log type | `--type`, mặc định `Làm task`. Gõ không dấu cũng được: `--type "review code"` |
| OT Type | `--ot OT-CS` / `--ot OT-SD` (chỉ khi là giờ OT) |

- Log vào **task thật**, không phải issue booking (issue của plan).
- Luôn in tóm tắt trước khi gửi (issue, giờ, Log type, giờ đã log trong ngày trước → sau). `--dry-run` chỉ in, không gửi.
- Thiếu trường bắt buộc nào (theo cấu hình Tempo của công ty) thì tool báo lỗi, không gửi.
- Không có lệnh sửa/xóa worklog: sửa trên giao diện Tempo.

**Lấy issue id từ key** (khi gõ tay): mở `https://<jira-site>/rest/api/3/issue/<KEY>?fields=id` trên trình duyệt đang đăng nhập Jira, lấy giá trị `"id"`. Hoặc xem `tempo worklogs`: worklog cũ có mô tả `Working on work item <KEY>` cho biết id của key đó.

```bash
tempo log 74929 1h30m --desc "Working on work item DMAGENTOBE-8" --dry-run
tempo log 74929 1h30m --desc "Working on work item DMAGENTOBE-8"
tempo log 80123 30m --desc "Review PR" --type "Review code" --start 14:00
```

## Dùng trong script / AI

Script, skill hay AI ghép tool này với tool khác (Jira, Mattermost...) thì đọc `--json`, không đọc text. Ví dụ một skill: `tempo day --json` → lấy `issueId` → tra key/tên qua Jira → hiển thị; hoặc tra key → id qua Jira → `tempo log <id> ... --json`.

**Exit code**

| Code | Nghĩa | Ví dụ |
|---|---|---|
| `0` | OK | |
| `1` | Lỗi khi chạy | API lỗi, mất mạng, token thiếu quyền (403) |
| `2` | Sai cú pháp / dữ liệu nhập | Ngày, thời lượng, Log type sai; truyền key thay vì id |
| `3` | Cần đăng nhập | Chưa `tempo login`, token hết hạn → người dùng tự chạy `tempo login` |

Lỗi luôn in ra stderr dạng `Lỗi: ...`; stdout chỉ có kết quả.

**Cấu trúc `--json`** (thời gian tính bằng giây; trường không biết thì là `null`):

| Lệnh | Trả về |
|---|---|
| `me` | `version`, `tempo.{ok, url}`, `accountId`, `loggedTodaySeconds` |
| `day` | `date`, `weekday`, `requiredSeconds`, `bookedSeconds`, `loggedSeconds`, `remainingSeconds`, `bookings[]`, `worklogs[]` |
| `plans` | `from`, `to`, `bookedSeconds`, `plans[]` |
| `worklogs` | `from`, `to`, `totalSeconds`, `worklogs[]` |
| `attrs` | `[{key, name, type, required, values[]}]` |
| `accounts` | `[{key, name, status}]` |
| `log` | `dryRun`, `createdId` (null khi dry-run), `worklog{issueId, date, startTime, startTimeSource, seconds, description, attributes}`, `loggedBeforeSeconds`, `loggedAfterSeconds` |

- Worklog: `id`, `issueId`, `date`, `startTime` (HH:MM), `seconds`, `description`, `attributes` (`{"Log type": "Làm task"}`).
- Booking / plan: `planId`, `itemType` (`ISSUE`/`PROJECT`), `itemId`, `issueId` (khi là issue), `date`, `startTime`, `seconds`, `description`.

## Dùng với Claude Code

Claude gọi `tempo` qua Bash tool rồi đọc output. Thêm rule từ [`claude-settings.example.json`](claude-settings.example.json) vào `~/.claude/settings.json` (merge vào mảng có sẵn, đừng ghi đè cả file):

| Nhóm | Lệnh | Hiệu lực |
|---|---|---|
| `allow` | `me`, `day`, `plans`, `worklogs`, `attrs`, `accounts` | Chỉ đọc, Claude chạy luôn |
| `ask` | `log` (kể cả `--dry-run`), `logout` | Lần nào cũng hỏi bạn duyệt |
| `deny` | `login`, đọc `~/.config/tempo/` | Claude không tự đăng nhập, không đọc được token |

## Bảo mật

- Token có quyền theo scope đã chọn, dưới danh nghĩa của bạn. Không dùng trên máy người khác truy cập được tài khoản của bạn.
- Không commit token: nằm ở `~/.config/tempo/`, ngoài repo, `.gitignore` cũng đã chặn.
- Worklog ảnh hưởng timesheet và KPI: luôn xem tóm tắt trước khi log. Tool không có lệnh submit period.
- Tool chỉ gọi URL thuộc Tempo API đã cấu hình (kể cả link phân trang).
- `tempo logout` chỉ xóa token trên máy. Muốn vô hiệu hẳn: Tempo → Settings → API Integration → Revoke.

## Xử lý lỗi

| Lỗi | Nguyên nhân | Cách xử lý |
|---|---|---|
| `Chưa cấu hình` / `Chưa đăng nhập` | Chưa chạy `tempo login` | Chạy `tempo login` |
| `Tempo token hết hạn, bị thu hồi hoặc sai` | Token hết hạn / bị revoke | Tạo token mới, `tempo login` |
| `HTTP 403 ... thiếu quyền (scope)` | Token không có quyền cho lệnh đó | Tạo token mới có quyền cần thiết |
| `Tempo cần issue id dạng số` | Truyền key `DMAGENTOBE-8` | Đổi key sang id (xem mục log giờ) |
| `Log type không có giá trị '…'` | Gõ sai Log type | Xem `tempo attrs` |

## Giới hạn

- Chỉ hiện issue id, không có key/tên issue (thuộc Jira).
- Không đọc "activities" (các khối gợi ý trên calendar Tempo), chỉ đọc plan và worklog.
- Chưa hỗ trợ: sửa/xóa worklog, submit/approve period.

## Cấu trúc

```text
tempo-cli/
├── tempo                         # script chính (Python 3.8+, stdlib)
├── claude-settings.example.json  # rule permission cho Claude Code
├── tests/test_tempo.py           # test offline (không gọi mạng)
├── README.md
└── .gitignore

~/.config/tempo/                  # tạo khi login, KHÔNG nằm trong repo
├── config.json                   # URL API + accountId
└── token                         # Tempo API token (600)
```

Chạy test:

```bash
cd ~/tempo-cli && python3 -I -m unittest discover -s tests -v
```
