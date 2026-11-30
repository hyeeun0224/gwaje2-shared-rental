"""[기능 변경] 공유 물품 대여 프로그램 - 수량·날짜 입력과 보조배터리 연체료 상한.

구조 (rental_after.py 를 그대로 이어받는다)
  규칙(Strategy)    : BatteryRule / BlanketRule / UmbrellaRule  ← rental_after.py 재사용
  FeeCap(Decorator) : 다른 규칙을 감싸 연체료에만 상한을 씌운다. 규칙 클래스는 수정하지 않는다.
  입력              : handle_text   "rent 품목 수량 사용자 날짜"
  저장              : load_state / save_state (JSON)

이 버전에서 달라진 것
  1) 명령 형식에 수량과 날짜 문자열이 들어간다.
  2) 보조배터리 연체료에 5,000원 상한이 붙는다. (FeeCap 데코레이터)
  3) 대여 기록에 수량·대여일·반납기한을 함께 저장해 부분 반납을 지원한다.

달라지지 않은 것
  품목별 대여 기간과 담요·우산의 연체료 규칙은 rental_after.py 와 동일하다.
"""
import json
import os
from datetime import date, timedelta

from rental_after import (
    RentalRule,
    BatteryRule,
    BlanketRule,
    UmbrellaRule,
    RentalError,
)

# ==================================
# 1. 기본 설정
# ==================================

DEFAULT_STOCK = {
    "보조배터리": 3,
    "담요": 5,
    "우산": 4
}

BATTERY_FEE_CAP = 5000   # 보조배터리 연체료 상한 (이번 변경에서 추가된 규칙)


# ==================================
# 2. Decorator: 연체료 상한
# ==================================

class FeeCap(RentalRule):
    """다른 규칙을 감싸서 연체료에만 상한을 씌우는 Decorator.

    - period 는 감싼 규칙의 값을 그대로 넘긴다(대여 기간은 바뀌지 않는다).
    - late_fee 는 감싼 규칙의 계산 결과를 min() 으로 자른다.
    - BatteryRule 같은 기존 규칙 클래스는 한 줄도 고치지 않는다.
    """

    def __init__(self, inner, cap):
        self.inner = inner
        self.cap = cap

    @property
    def period(self):
        return self.inner.period

    def late_fee(self, late_days):
        return min(self.inner.late_fee(late_days), self.cap)


RULES = {
    "보조배터리": FeeCap(BatteryRule(), BATTERY_FEE_CAP),
    "담요": BlanketRule(),
    "우산": UmbrellaRule(),
}

STATE_FILE = "rental_state.json"


# ==================================
# 3. 날짜 처리
# ==================================

def parse_date(value, reference_year=None):
    parts = value.replace("-", "/").split("/")

    if len(parts) == 2:
        month, day = map(int, parts)
        year = reference_year or date.today().year
    elif len(parts) == 3:
        year, month, day = map(int, parts)
    else:
        raise ValueError("날짜 형식은 12/1로 입력하세요.")

    return date(year, month, day)


def format_date(d):
    return f"{d.month}/{d.day}"


# ==================================
# 4. 대여 기록 저장 및 불러오기
# ==================================

def load_state(path=STATE_FILE):
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            state = json.load(f)

        state.setdefault("stock", DEFAULT_STOCK.copy())
        state.setdefault("loans", [])
        return state

    return {
        "stock": DEFAULT_STOCK.copy(),
        "loans": []
    }


def save_state(state, path=STATE_FILE):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=4)


# ==================================
# 5. 연체료 계산
# ==================================

def calculate_fee(item, late_days, quantity=1):
    """규칙 객체에 계산을 맡긴다. 상한은 FeeCap 이 처리하므로 여기서 자르지 않는다."""
    if late_days <= 0:
        return 0
    return RULES[item].late_fee(late_days) * quantity


# ==================================
# 6. 명령어 처리
# ==================================

def handle_text(line, state, path=STATE_FILE):

    if isinstance(line, tuple):
        line = " ".join(map(str, line))

    if not isinstance(line, str):
        return "잘못된 입력입니다."

    parts = line.strip().split()

    if len(parts) != 5:
        return (
            "입력 형식: rent 품목 수량 사용자 날짜 "
            "또는 return 품목 수량 사용자 날짜"
        )

    action, item, quantity_text, user, date_text = parts

    if action not in ("rent", "return"):
        return "rent 또는 return을 입력하세요."

    if item not in RULES:
        return "등록되지 않은 품목입니다."

    try:
        quantity = int(quantity_text)

        if quantity <= 0:
            return "수량은 1개 이상 입력하세요."

        if action == "rent":
            rent_date = parse_date(date_text)

            # 재고 확인
            available = state["stock"][item]

            if quantity > available:
                return (
                    f"재고 부족입니다. "
                    f"현재 재고는 {available}개입니다."
                )

            # 반납 기한 계산 (규칙 객체가 담당)
            due_date = rent_date + timedelta(days=RULES[item].period)

            # 대여 처리
            state["stock"][item] -= quantity

            state["loans"].append({
                "item": item,
                "quantity": quantity,
                "user": user,
                "rent_date": rent_date.isoformat(),
                "due_date": due_date.isoformat()
            })

            save_state(state, path)

            return (
                f"{user}님이 {format_date(rent_date)}에 "
                f"{item} {quantity}개를 대여했습니다.\n"
                f"반납 기한: {format_date(due_date)}\n"
                f"현재 재고: {state['stock'][item]}개"
            )

        # ==================================
        # 7. 반납 처리
        # ==================================

        matches = [
            loan for loan in state["loans"]
            if loan["item"] == item
            and loan["user"] == user
        ]

        if not matches:
            return "대여 기록이 없습니다."

        loan = matches[0]

        if quantity > int(loan["quantity"]):
            return (
                f"반납 수량이 대여 수량보다 많습니다. "
                f"대여 수량은 {loan['quantity']}개입니다."
            )

        rent_date = date.fromisoformat(loan["rent_date"])
        due_date = date.fromisoformat(loan["due_date"])

        return_date = parse_date(
            date_text,
            reference_year=rent_date.year
        )

        if (
            len(date_text.replace("-", "/").split("/")) == 2
            and return_date < rent_date
        ):
            return_date = date(
                return_date.year + 1,
                return_date.month,
                return_date.day
            )

        if return_date < rent_date:
            return "반납 날짜가 대여 날짜보다 빠릅니다."

        late_days = max(
            0,
            (return_date - due_date).days
        )

        fee = calculate_fee(item, late_days, quantity)

        # 반납 수량만큼 대여 기록 차감
        loan["quantity"] = int(loan["quantity"]) - quantity

        if loan["quantity"] == 0:
            state["loans"].remove(loan)

        # 재고 복구
        state["stock"][item] += quantity

        save_state(state, path)

        message = (
            f"{user}님이 {format_date(rent_date)}에 대여한 "
            f"{item} {quantity}개를 "
            f"{format_date(return_date)}에 반납했습니다.\n"
        )

        if late_days > 0:
            message += (
                f"연체되었습니다.\n"
                f"연체 일수: {late_days}일\n"
                f"연체료: {fee}원\n"
            )
        else:
            message += (
                "연체되지 않았습니다.\n"
                "연체료: 0원\n"
            )

        message += f"현재 재고: {state['stock'][item]}개"

        return message

    except ValueError:
        return "날짜 또는 수량을 올바르게 입력하세요."


# ==================================
# 8. 기존 검사 코드 호환용 함수
# ==================================

def run(commands, path):
    state = load_state(path)
    results = []

    for command in commands:
        results.append(
            handle_text(command, state, path)
        )

    return results


# ==================================
# 9. 프로그램 실행
# ==================================

def main(path=STATE_FILE):

    state = load_state(path)

    print("===== 공유 물품 대여 프로그램 =====")
    print("현재 재고:", state["stock"])
    print()
    print("대여: rent 품목 수량 사용자 날짜")
    print("반납: return 품목 수량 사용자 날짜")
    print("종료: quit")
    print()

    while True:
        command = input("입력: ").strip()

        if command.lower() == "quit":
            print("대여 기록이 저장되었습니다.")
            break

        print(handle_text(command, state, path))
        print()


if __name__ == "__main__":
    main()
