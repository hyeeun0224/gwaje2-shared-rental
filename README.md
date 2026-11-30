# 공유 물품 대여 프로그램

**저장소:** https://github.com/hyeeun0224/gwaje2-shared-rental

**제출 ZIP:** [gwaje2-2026271505-ohyeeun.zip](gwaje2-2026271505-ohyeeun.zip) — 코드·검사 결과·보고서 PDF·웹 앱·실행 화면을 같은 구성으로 묶은 파일입니다.

공유 물품(보조배터리·담요·우산)의 대여·반납, 재고, 대여 기록을 관리하는 과제 2 프로그램입니다.
콘솔 프로그램 3종(구조 개선 전 / Strategy 패턴 적용 후 / 기능 변경)과 검사 코드, 그리고 **같은 로직을 그대로 사용하는 웹 화면**을 함께 담았습니다.

| 구성 | 내용 |
|---|---|
| 콘솔 버전 | `rental_before.py` → `rental_after.py`(Strategy 패턴) → `rental_changed.py`(수량·날짜·연체료 상한) |
| 웹 버전 | `webapp/` — Flask + HTML/CSS/JS, `rental_changed.py` 의 함수를 직접 호출 |
| 검사 | `test_rental.py` — 51개 항목 전부 통과 (`test_results.txt`) |

---

## 1. 빠른 실행

```bash
# 1) 콘솔 버전
python rental_changed.py

# 2) 검사 (51개 항목)
python test_rental.py

# 3) 웹 버전
pip install flask
python webapp/app.py
#   -> 브라우저에서 http://127.0.0.1:8000 접속
```

Python 3.9 이상이면 동작합니다. 콘솔 버전은 표준 라이브러리만 사용하고, 웹 버전만 Flask가 필요합니다.

---

## 2. 웹 화면 (가산점 · 앱/웹 구현)

`webapp/` 은 화면만 있는 모형이 아니라, **제출한 Python 코드가 실제로 판정을 수행하는 웹 앱**입니다.

```
브라우저(대여/반납 화면)
   │  POST /api/command  {action, item, quantity, user, date}
   ▼
webapp/app.py  ──  "rent 보조배터리 1 오혜은 2026-11-30" 문자열로 변환
   ▼
rental_changed.handle_text()   ← 과제에서 제출한 함수 그대로
   ├─ 재고 검사 / 기한 계산 / 연체료 계산(상한 5,000원) / 반납 기록 차감
   └─ save_state() → webapp/rental_state.json
   ▼
결과 문자열 + 갱신된 재고·대여 기록을 JSON으로 응답 → 화면 갱신
```

### 구현 방식

| 결정 | 선택 | 이유 |
|---|---|---|
| 서버 | Flask (`webapp/app.py`) | 표준 라이브러리만 쓰는 콘솔 코드에 가장 적은 코드로 HTTP를 붙일 수 있고, 라우팅·JSON 응답이 기본 제공됨 |
| 화면 | 프레임워크 없는 HTML/CSS/JS (`index.html`, `assets/`) | 빌드 도구 없이 `python webapp/app.py` 만으로 실행되어 채점 환경에서 그대로 확인 가능 |
| 상태 | `rental_state.json` (콘솔과 같은 파일 형식) | 웹과 콘솔이 같은 `load_state` / `save_state` 를 쓰므로 저장 형식이 갈라지지 않음 |
| 규칙 | `rental_changed.py` 를 `import` | 판정 로직을 웹에 다시 쓰지 않아 콘솔과 결과가 어긋나지 않음 |

웹 계층이 직접 하는 일은 세 가지뿐입니다. ① 입력 칸을 명령 문자열로 조립, ② 비어 있는 칸 안내, ③ 응답 JSON 을 화면에 반영. 재고·기한·연체료·부분 반납 판정은 모두 `rental_changed.handle_text()` 가 수행합니다.

### 서버 API

| 메서드 | 경로 | 요청 | 응답 |
|---|---|---|---|
| GET | `/` | — | `index.html` |
| GET | `/api/state` | — | 품목별 재고·규칙, 대여 기록(D-day·예상 연체료), 오늘 날짜 |
| POST | `/api/command` | `{"action","item","quantity","user","date"}` | `{ok, message, command, state}` — `message` 는 콘솔과 같은 문자열 |
| POST | `/api/reset` | — | 저장 파일 삭제 후 기본 재고 상태 |
| GET | `/api/health` | — | `{ok, core, state_file}` (실행 확인용) |

빈 칸은 400 과 함께 `품목을 선택하세요.` / `수량은 1개 이상 입력하세요.` / `사용자 이름을 입력하세요.` / `날짜를 입력하세요. 예: 12/1` 로 안내하고, 값이 채워진 요청의 판정은 전부 핵심 함수가 담당합니다.

### 화면에서 할 수 있는 일

- **대여**: 품목 카드 선택 → 수량(1~99) → 사용자 → 날짜 → `대여 처리`
- **반납**: 대여 중인 기록을 고르면 사용자·품목이 자동 입력 → `반납 처리`
- **재고 현황**: 품목별 재고/전체 재고 막대, 재고 0이면 카드에 `재고 없음` 표시
- **대여 중인 기록**: 반납 기한, D-day, 연체 일수와 예상 연체료
- **처리 기록**: 이번 화면에서 실행한 명령(`rent ...`)과 결과 메시지 누적
- **초기 상태로**: 저장 파일을 지우고 기본 재고로 복귀 (두 번 눌러 확인)

### 동작 근거

`과제2_공유물품대여_원본.ipynb` 의 모든 규칙이 웹 화면에서도 동일하게 적용됩니다.

| 확인 항목 | 웹 화면에서의 결과 | 근거 코드 |
|---|---|---|
| 보조배터리 대여 기한 2일 | `11/30` 대여 → `반납 기한: 12/2` | `BatteryRule.period = 2` (→ `FeeCap.period`) |
| 보조배터리 연체료 1일 500원 | `12/9` 반납 → 연체 7일, **3,500원** | `BatteryRule.late_fee()` = `late_days * 500` |
| 연체료 상한 5,000원 | `12/28` 반납 → 연체 26일, **5,000원** | `FeeCap.late_fee()` = `min(inner.late_fee(), cap)` |
| 담요 연체료 고정 1,000원 | 연체 시 1개당 1,000원 | `BlanketRule.late_fee()` |
| 우산 연체료 없음 | 연체해도 0원 | `UmbrellaRule.late_fee()` |
| 재고 초과 거절 | 우산 5개 대여 → `재고 부족입니다. 현재 재고는 4개입니다.` | `quantity > available` |
| 대여 기록 없음 | `대여 기록이 없습니다.` | `matches` 검사 |
| 수량 단위 부분 반납 | 2개 대여 후 1개 반납 → 기록 수량 1로 차감 | `loan["quantity"] -= quantity` (rental_changed.py 251행) |
| JSON 저장 | 앱을 껐다 켜도 재고·기록 유지 (`webapp/rental_state.json`) | `save_state()` |

### 제출 전 점검

| 구분 | 점검 방법 | 결과 |
|---|---|---|
| 기능 | 대여·반납·부분 반납·재고 초과·상한 5,000원·기록 없는 반납·잘못된 날짜를 화면에서 직접 실행 | 모두 콘솔과 같은 문구로 처리·거절 |
| 반응형 | 1440 / 1024 / 768 / 390px 뷰포트에서 가로 스크롤 발생 여부 확인 | 네 화면 모두 `overflow 0` |
| 콘솔 오류 | 브라우저 콘솔·네트워크 응답 수집 | 오류 0건, 4xx/5xx 0건(빈 칸 400 은 정상 안내) |
| 접근성 | 폼 라벨 연결, 결과 영역 `aria-live`, 동작 선택 `aria-pressed`, 수량 버튼 `aria-label`, 키보드 탭 이동 | 적용 확인, 탭 선택 상태가 화면과 함께 갱신됨 |
| 오류 대응 | 서버 미실행·저장 파일 손상 시 안내 | 연결 실패 문구 표시, API 오류는 HTML 대신 JSON 으로 안내 |
| 아이콘 | 파비콘 요청 | 인라인 SVG 로 대체해 404 제거 |

#### 실행 화면

**대여 처리 후 (재고·대여 기록·결과 메시지가 같은 화면에서 갱신됨)**

![대여 처리 화면](docs/screenshots/01-main.png)

**반납 처리 후 (기한 12/2, 12/9 반납 → 연체 7일 / 3,500원 자동 계산)**

![반납 처리 화면](docs/screenshots/02-return.png)

**모바일 화면 (390px)**

![모바일 화면](docs/screenshots/03-mobile.png)

---

## 3. 파일 구성

```text
gwaje2-shared-rental/
├── README.md
├── requirements.txt
├── rental_before.py          # 구조 개선 전: 한 함수에 if/elif 로 규칙 처리
├── rental_after.py           # 구조 개선 후: Strategy 패턴 + 역할 분리
├── rental_changed.py         # 기능 변경: 수량·날짜·연체료 상한 → 웹 버전이 사용
├── test_rental.py            # 세 버전 비교 검사 (51개 항목)
├── test_results.txt          # 검사 실행 결과 (실패 0건)
├── examples/
│   └── sample_commands.txt
├── webapp/
│   ├── app.py                # Flask API (rental_changed 를 import 해서 호출)
│   ├── index.html
│   └── assets/
│       ├── style.css
│       └── app.js
└── docs/
    ├── 과제2_보고서.pdf        # 제출용 보고서 (A4 5쪽)
    ├── 보고서.html             # 보고서 원본 (HTML)
    └── screenshots/
```

- 실행 중 `rental_state.json`(콘솔) / `webapp/rental_state.json`(웹)이 생성됩니다.
- 검사 코드는 임시 폴더의 JSON을 사용해 실제 대여 데이터와 섞이지 않습니다.

---

## 4. 실행 방법 (자세히)

### 4-1. 콘솔 버전

```bash
python rental_changed.py
```

```text
대여: rent 품목 수량 사용자 날짜
반납: return 품목 수량 사용자 날짜
종료: quit
```

```text
rent 보조배터리 1 오혜은 12/1
return 보조배터리 1 오혜은 12/9
rent 우산 5 오혜은 12/1
quit
```

- 날짜는 `12/1` 또는 `2026/12/1` 형식
- 우산 5개는 기본 재고 4개를 넘으므로 `재고 부족입니다. 현재 재고는 4개입니다.` 로 거절

### 4-2. 구조 개선 전·후 비교

```python
import rental_before, rental_after

commands = [("rent", "보조배터리", "hana", 1), ("return", "보조배터리", "hana", 6)]
print(rental_before.run(commands, "before.json"))
print(rental_after.run(commands, "after.json"))   # 출력·저장 결과가 완전히 같음
```

### 4-3. 웹 버전

```bash
pip install flask
python webapp/app.py        # 기본 포트 8000 (환경변수 PORT 로 변경)
```

접속: `http://127.0.0.1:8000`

- 저장 파일 위치를 바꾸려면 `RENTAL_STATE=/경로/state.json python webapp/app.py`
- 화면 초기화는 우측 상단 `초기 상태로` → 한 번 더 누르면 `webapp/rental_state.json` 이 삭제됩니다.
- 서버 API
  - `GET  /api/state` — 재고·대여 기록·규칙
  - `POST /api/command` — `{"action":"rent","item":"담요","quantity":1,"user":"김하나","date":"2026-11-30"}`
  - `POST /api/reset` — 초기 상태

---

## 5. 검사 결과

`python test_rental.py` 는 검사마다 **예상**과 **실제**를 함께 출력하고, 결과를 `test_results.txt` 에 저장합니다.

```text
[PASS] 정상 대여 및 반납 출력 | 예상: 동일 | 실제: 동일
[PASS] 정상 대여 및 반납 저장 JSON | 예상: 동일 | 실제: 동일
...
[PASS] 잘못된 입력 출력 | 예상: 동일 | 실제: 동일
[PASS] 잘못된 입력 저장 JSON | 예상: 동일 | 실제: 동일
[PASS] 수량 0 거절 | 예상: 수량은 1개 이상 입력하세요. | 실제: 수량은 1개 이상 입력하세요.
[PASS] 없는 날짜(13/45) 거절 | 예상: 날짜 또는 수량을 올바르게 입력하세요. | 실제: 날짜 또는 수량을 올바르게 입력하세요.
[PASS] 16일 연체료(상한) | 예상: 연체료: 5000원 | 실제: 연체료: 5000원
[PASS] 보조배터리 규칙이 FeeCap 으로 감싸짐 | 예상: True | 실제: True
[PASS] 감싼 규칙은 BatteryRule 그대로 | 예상: BatteryRule | 실제: BatteryRule

총 검사: 51건
실패 0건
모든 검사 통과!
```

| 구분 | 검사 수 | 내용 |
|---|---:|---|
| 1부 개선 전 · 후 비교 | 14 | 같은 명령 6묶음의 출력·저장 JSON 비교(12) + 오류 후 재고 유지(2) |
| 2-1 정상 대여 · 반납 | 5 | 기한, 재고, 연체 없음, 재고 복구, 기록 정리 |
| 2-2 경계 상황 | 5 | 재고 초과, 재고 유지, 기한 당일 반납, 부분 반납 |
| 2-3 잘못된 입력 | 10 | 수량 0·문자, 13/45, 없는 품목·동작, 인자 수, 기록 없음, 반납 수량 초과 |
| 2-4 연체료와 상한 | 6 | 4,500 / 5,000 / 상한 5,000, 담요 1,000 고정, 우산 0원 |
| 2-5 변경 구조 확인 | 7 | `FeeCap` 타입, `inner` 가 `BatteryRule`, 기간 유지, 상한 값 교체 |
| 2-6 저장 파일 | 4 | 파일 생성, 저장 재고, 기록 항목, 다시 읽은 기한 |

---

## 6. 품목별 규칙

| 품목 | 대여 기간 | 연체료 |
|---|---:|---|
| 보조배터리 | 2일 | 1일당 500원, 최대 5,000원 |
| 담요 | 3일 | 연체 시 1개당 1,000원 |
| 우산 | 2일 | 없음 |

기본 재고는 보조배터리 3개, 담요 5개, 우산 4개입니다.

---

## 7. GitHub 업로드 (가산점 · 저장소)

- 저장소: **https://github.com/hyeeun0224/gwaje2-shared-rental**
- 코드, README, 실행 화면, 보고서가 모두 포함되어 있어 교수·조교가 그대로 확인할 수 있습니다.
- 별도 설치 없이 `python test_rental.py` 로 검사 결과를 재현할 수 있습니다.
