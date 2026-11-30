"""공유 물품 대여 프로그램 - 웹 버전 (Flask)

이 파일은 콘솔 프로그램 `rental_changed.py` 를 그대로 불러와 사용한다.
즉, 웹 화면의 대여/반납 판정, 재고 검사, 연체료 계산, JSON 저장은
모두 과제에서 제출한 핵심 함수(load_state / handle_text / calculate_fee)가 수행한다.
웹 계층은 "명령 문자열을 만들어 넘기고, 결과 문자열과 상태를 JSON으로 돌려주는" 역할만 한다.

실행
    python webapp/app.py
    -> http://127.0.0.1:8000

상태 파일
    webapp/rental_state.json  (환경변수 RENTAL_STATE 로 경로 변경 가능)
"""
import os
import sys
from datetime import date
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory

BASE = Path(__file__).resolve().parent
ROOT = BASE.parent
sys.path.insert(0, str(ROOT))

import rental_changed as core  # noqa: E402  (과제에서 제출한 핵심 모듈)

app = Flask(__name__, static_folder=str(BASE), static_url_path="")

STATE_PATH = Path(os.environ.get("RENTAL_STATE", str(BASE / "rental_state.json")))

# 웹 화면에서 보여줄 품목 정보 (그림/설명). 규칙(기간·연체료)은 core.RULES 를 그대로 쓴다.
ITEM_INFO = {
    "보조배터리": {
        "unit": "개",
        "summary": "휴대폰 충전용 보조배터리",
        "tone": "battery",
    },
    "담요": {
        "unit": "장",
        "summary": "도서관·열람실용 무릎 담요",
        "tone": "blanket",
    },
    "우산": {
        "unit": "자루",
        "summary": "장우산 · 비 오는 날 대여",
        "tone": "umbrella",
    },
}

FEE_TEXT = {
    "보조배터리": "1일당 500원 (최대 5,000원)",
    "담요": "연체 시 1개당 1,000원",
    "우산": "연체료 없음",
}


def _load():
    state = core.load_state(str(STATE_PATH))
    # 기본 재고(설정값)는 화면의 재고 막대에서 '전체'로 사용한다.
    return state


def _late_days(due_date_text):
    due = date.fromisoformat(due_date_text)
    return max(0, (date.today() - due).days)


def _serialize(state):
    """화면에 필요한 형태로 상태를 가공한다. (계산은 core.calculate_fee 사용)"""
    loans = []
    for loan in state["loans"]:
        late = _late_days(loan["due_date"])
        loans.append(
            {
                "item": loan["item"],
                "user": loan["user"],
                "quantity": int(loan["quantity"]),
                "rent_date": loan["rent_date"],
                "due_date": loan["due_date"],
                "late_days": late,
                "expected_fee": core.calculate_fee(
                    loan["item"], late, int(loan["quantity"])
                )
                if late > 0
                else 0,
            }
        )
    loans.sort(key=lambda x: (x["due_date"], x["user"]))

    items = []
    for name, rule in core.RULES.items():
        items.append(
            {
                "name": name,
                "stock": state["stock"][name],
                "total": core.DEFAULT_STOCK[name],
                "period": rule.period,
                "fee_text": FEE_TEXT.get(name, "-"),
                "unit": ITEM_INFO[name]["unit"],
                "summary": ITEM_INFO[name]["summary"],
                "tone": ITEM_INFO[name]["tone"],
            }
        )

    return {
        "items": items,
        "loans": loans,
        "today": date.today().isoformat(),
        "state_file": STATE_PATH.name,
    }


@app.get("/")
def index():
    return send_from_directory(BASE, "index.html")


@app.get("/api/state")
def get_state():
    return jsonify(_serialize(_load()))


@app.post("/api/command")
def post_command():
    data = request.get_json(silent=True) or {}
    action = str(data.get("action", "")).strip()
    item = str(data.get("item", "")).strip()
    user = str(data.get("user", "")).strip()
    quantity = str(data.get("quantity", "")).strip()
    day = str(data.get("date", "")).strip()

    if action not in ("rent", "return"):
        return jsonify({"ok": False, "message": "rent 또는 return을 입력하세요.", "state": _serialize(_load())}), 400

    # 화면에서 비어 있는 칸만 먼저 걸러 안내 문구를 분명히 한다.
    # 재고·기한·연체료 같은 규칙 판정은 아래 core.handle_text 가 그대로 담당한다.
    blanks = [
        (item, "품목을 선택하세요."),
        (quantity, "수량은 1개 이상 입력하세요."),
        (user, "사용자 이름을 입력하세요."),
        (day, "날짜를 입력하세요. 예: 12/1"),
    ]
    for value, message in blanks:
        if not value:
            return jsonify(
                {"ok": False, "message": message, "state": _serialize(_load())}
            ), 400

    # 콘솔 프로그램과 완전히 같은 명령 문자열 형식으로 변환해 넘긴다.
    line = " ".join([action, item, quantity, user, day])

    state = _load()
    message = core.handle_text(line, state, str(STATE_PATH))
    ok = ("대여했습니다" in message) or ("반납했습니다" in message)

    return jsonify(
        {
            "ok": ok,
            "message": message,
            "command": line,
            "state": _serialize(state),
        }
    )


@app.post("/api/reset")
def reset():
    """데모/검사용 초기화. 저장 파일을 지우면 기본 재고로 다시 시작한다."""
    if STATE_PATH.exists():
        STATE_PATH.unlink()
    return jsonify({"ok": True, "state": _serialize(_load())})


@app.errorhandler(Exception)
def handle_error(error):
    """API 경로에서 예상하지 못한 오류가 나면 HTML 대신 JSON 으로 알린다."""
    if not request.path.startswith("/api/"):
        raise error
    return (
        jsonify(
            {
                "ok": False,
                "message": "서버가 요청을 처리하지 못했습니다. 터미널 로그와 저장 파일을 확인하세요.",
            }
        ),
        500,
    )


@app.get("/api/health")
def health():
    return jsonify({"ok": True, "core": core.__name__, "state_file": str(STATE_PATH)})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8000"))
    print(f"공유 물품 대여 웹앱 -> http://127.0.0.1:{port}")
    app.run(host="0.0.0.0", port=port, debug=False)
