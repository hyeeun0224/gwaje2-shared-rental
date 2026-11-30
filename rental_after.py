"""[구조 개선 후] 공유 물품 대여 프로그램 - 역할을 나누고 Strategy 패턴을 적용한 버전.

역할 분리
  RentalRule(Strategy) : 품목별 대여 기간 / 연체료 계산 규칙 (품목마다 따로 만든 클래스)
  RentalStore          : JSON 파일 읽기/쓰기 (저장 담당)
  parse_command        : 입력 검사 (입력 담당)
  RentalService        : 검사 -> 재고 -> 규칙 호출 -> 저장 순서를 조율 (처리 담당)
출력 문자열과 저장 JSON은 rental_before.py 와 똑같아야 한다.
"""
import json
import os


class RentalError(Exception):
    """'ERR ...' 로 보여줄 오류 (잘못된 입력, 재고 없음 등)"""
    pass


# ---------------- Strategy: 품목별 규칙 ----------------
class RentalRule:
    """규칙의 기본 모양. 하위 클래스가 period(대여 기간)와 late_fee(연체료)를 정한다."""
    period = 1

    def due_day(self, day):
        return day + self.period

    def late_fee(self, late_days):
        return 0


class BatteryRule(RentalRule):
    period = 2

    def late_fee(self, late_days):
        return late_days * 500           # 연체 1일당 500원


class BlanketRule(RentalRule):
    period = 3

    def late_fee(self, late_days):
        if late_days > 0:
            return 1000                  # 연체 시 1000원 고정
        return 0


class UmbrellaRule(RentalRule):
    period = 2

    def late_fee(self, late_days):
        return 0                         # 연체료 없음


RULES = {"보조배터리": BatteryRule(), "담요": BlanketRule(), "우산": UmbrellaRule()}
DEFAULT_STOCK = {"보조배터리": 3, "담요": 5, "우산": 4}


# ---------------- 입력 검사 ----------------
def parse_command(cmd):
    """(동작, 품목, 사용자, 날짜) 형식이 맞는지 검사한다. 틀리면 RentalError."""
    if not isinstance(cmd, (tuple, list)) or len(cmd) != 4:
        raise RentalError("잘못된 입력")
    action, item, user, day = cmd
    if action not in ("rent", "return"):
        raise RentalError("잘못된 입력")
    if not isinstance(user, str) or user.strip() == "":
        raise RentalError("잘못된 입력")
    if type(day) is not int or day < 0:   # type(...) is not int : True/False 같은 값도 걸러냄
        raise RentalError("잘못된 입력")
    return action, item, user, day


# ---------------- 저장 ----------------
class RentalStore:
    def __init__(self, path, default_stock):
        self.path = path
        self.default_stock = default_stock

    def load(self):
        if os.path.exists(self.path):
            with open(self.path, encoding="utf-8") as f:
                return json.load(f)
        return {"stock": dict(self.default_stock), "loans": []}

    def save(self, state):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, sort_keys=True, indent=1)


# ---------------- 처리 ----------------
class RentalService:
    def __init__(self, store, rules):
        self.store = store
        self.rules = rules
        self.state = store.load()        # {"stock": {...}, "loans": [...]}

    def handle(self, cmd):
        """명령 하나를 처리하고 결과 문자열을 돌려준다."""
        try:
            action, item, user, day = parse_command(cmd)
            if item not in self.rules or item not in self.state["stock"]:
                raise RentalError("알 수 없는 품목")
            rule = self.rules[item]
            if action == "rent":
                msg = self._rent(rule, item, user, day)
            else:
                msg = self._return(rule, item, user, day)
        except RentalError as e:
            return "ERR " + str(e)
        self.store.save(self.state)      # 값이 바뀐 직후(성공했을 때만) 저장
        return msg

    def _rent(self, rule, item, user, day):
        if self.state["stock"][item] <= 0:
            raise RentalError("재고 없음")
        due = rule.due_day(day)
        self.state["stock"][item] -= 1
        self.state["loans"].append({"item": item, "user": user, "due": due})
        return "OK 대여 " + item + " " + user + " 기한 " + str(due) + "일차"

    def _return(self, rule, item, user, day):
        loan = None
        for one in self.state["loans"]:  # 같은 품목, 같은 사용자의 대여 기록 찾기
            if one["item"] == item and one["user"] == user:
                loan = one
                break
        if loan is None:
            raise RentalError("대여 기록 없음")
        late = max(0, day - loan["due"])  # 연체일 (기한 안에 반납하면 0)
        fee = rule.late_fee(late)
        self.state["loans"].remove(loan)
        self.state["stock"][item] += 1
        return ("OK 반납 " + item + " " + user + " 연체 " + str(late) + "일 연체료 "
                + str(fee) + "원")


def build_service(path, rules=RULES, stock=DEFAULT_STOCK):
    return RentalService(RentalStore(path, stock), rules)


def run(commands, path, rules=RULES, stock=DEFAULT_STOCK):
    service = build_service(path, rules, stock)
    results = []
    for cmd in commands:
        results.append(service.handle(cmd))
    return results
