"""공유 물품 대여 프로그램 검사.

1부  개선 전(rental_before) · 개선 후(rental_after)  같은 입력 비교
     - 정상 / 경계 / 잘못된 입력을 모두 넣고 출력 문자열과 저장 JSON을 비교한다.
2부  기능 변경(rental_changed) 검사
     - 정상, 경계(기한 당일·재고 0·부분 반납), 잘못된 입력, 연체료 상한
     - FeeCap 데코레이터가 실제로 적용되었는지 구조 확인
3부  결과 출력 및 test_results.txt 저장

검사마다 "예상"과 "실제"를 함께 기록한다.
"""
import json
import os
import tempfile

import rental_before as before
import rental_after as after
import rental_changed as changed
from rental_after import BatteryRule

fails = 0
total = 0
results = []


# ----------------------------------
# 기록 도우미
# ----------------------------------

def section(title):
    results.append("")
    results.append("== " + title + " ==")


def brief(value):
    text = str(value).replace("\n", " / ")
    return text if len(text) <= 70 else text[:67] + "..."


def check(name, expected, actual):
    """예상과 실제를 비교해 한 줄로 기록한다."""
    global fails, total
    total += 1
    ok = expected == actual
    if not ok:
        fails += 1
    results.append(
        f"[{'PASS' if ok else 'FAIL'}] {name} | 예상: {brief(expected)} | 실제: {brief(actual)}"
    )
    return ok


def line_with(text, keyword):
    """결과 문자열에서 특정 문구가 들어 있는 줄만 뽑는다(예상/실제 비교용)."""
    for line in text.splitlines():
        if keyword in line:
            return line.strip()
    return "(없음)"


def same(a, b):
    return "동일" if a == b else "다름"


# ----------------------------------
# 1부. 개선 전 / 개선 후 비교
# ----------------------------------

BEFORE_AFTER_CASES = [
    ("정상 대여 및 반납",
     [("rent", "보조배터리", "hana", 1),
      ("return", "보조배터리", "hana", 3)]),

    ("담요 기한 내 반납",
     [("rent", "담요", "min", 5),
      ("return", "담요", "min", 8)]),

    ("품목별 연체료",
     [("rent", "보조배터리", "hana", 1),
      ("return", "보조배터리", "hana", 6),
      ("rent", "담요", "min", 1),
      ("return", "담요", "min", 9),
      ("rent", "우산", "jun", 1),
      ("return", "우산", "jun", 9)]),

    ("재고 부족 및 복구",
     [("rent", "우산", "a", 1),
      ("rent", "우산", "b", 1),
      ("rent", "우산", "c", 1),
      ("rent", "우산", "d", 1),
      ("rent", "우산", "e", 1),
      ("return", "우산", "a", 2),
      ("rent", "우산", "e", 2)]),

    # 잘못된 입력 9종: 두 버전의 오류 문구와 상태 변화가 같아야 한다.
    ("잘못된 입력",
     [("rent", "보조배터리", "hana", 1),     # 파일 생성을 위한 정상 명령 1건
      ("buy", "우산", "a", 1),               # 없는 동작
      ("rent", "자전거", "a", 1),            # 없는 품목
      ("rent", "우산", "", 1),               # 빈 사용자
      ("rent", "우산", 123, 1),              # 사용자가 문자열이 아님
      ("rent", "우산", "a", -1),             # 음수 날짜
      ("rent", "우산", "a", True),           # bool 은 int 로 통과하면 안 됨
      ("rent", "우산", "a", "1"),            # 날짜가 문자열
      ("rent", "우산", "a"),                 # 인자 수 부족
      "rent 우산 a 1"]),                     # 튜플이 아닌 문자열

    ("대여 기록 없는 반납",
     [("rent", "담요", "a", 0),
      ("return", "담요", "b", 1),            # 다른 사용자
      ("return", "우산", "a", 1)]),          # 대여한 적 없는 품목
]

section("1. 개선 전 / 개선 후 같은 입력 비교")

with tempfile.TemporaryDirectory() as folder:
    for index, (name, commands) in enumerate(BEFORE_AFTER_CASES, start=1):
        # 사례마다 새 파일을 써서 앞 사례의 상태가 넘어오지 않게 한다.
        path1 = os.path.join(folder, f"before_{index}.json")
        path2 = os.path.join(folder, f"after_{index}.json")

        result1 = before.run(commands, path1)
        result2 = after.run(commands, path2)

        check(name + " 출력", "동일", same(result1, result2))

        with open(path1, encoding="utf-8") as f:
            data1 = json.load(f)
        with open(path2, encoding="utf-8") as f:
            data2 = json.load(f)

        check(name + " 저장 JSON", "동일", same(data1, data2))

        # 잘못된 입력이 상태를 바꾸지 않았는지: 오류 문구가 섞여 있어도 재고는 그대로
        expected_stock = {
            "잘못된 입력": "보조배터리 2개 / 담요 5개",   # 정상 1건만 반영
            "대여 기록 없는 반납": "보조배터리 3개 / 담요 4개",
        }.get(name)
        if expected_stock:
            check(name + " 오류 후 재고", expected_stock,
                  f"보조배터리 {data2['stock']['보조배터리']}개 / 담요 {data2['stock']['담요']}개")


# ----------------------------------
# 2부. 기능 변경 버전 검사
# ----------------------------------

def run_new(commands):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "state.json")
        state = changed.load_state(path)
        output = [changed.handle_text(c, state, path) for c in commands]
        return output, state, path


section("2-1. 정상 대여 · 반납")

output, state, _ = run_new([
    "rent 보조배터리 1 hana 12/1",
    "return 보조배터리 1 hana 12/3",
])

check("보조배터리 대여 기한", "반납 기한: 12/3", line_with(output[0], "반납 기한:"))
check("대여 후 재고", "현재 재고: 2개", line_with(output[0], "현재 재고:"))
check("기한 내 반납 안내", "연체되지 않았습니다.", line_with(output[1], "연체"))
check("반납 후 재고 복구", 3, state["stock"]["보조배터리"])
check("반납 후 대여 기록 정리", 0, len(state["loans"]))

section("2-2. 경계 상황")

output, state, _ = run_new(["rent 우산 5 hana 12/1"])
check("재고 초과 대여 거절", "재고 부족입니다. 현재 재고는 4개입니다.", output[0])
check("재고 초과 시 재고 유지", 4, state["stock"]["우산"])

output, state, _ = run_new([
    "rent 담요 1 m 12/1",
    "return 담요 1 m 12/4",
])
check("기한 당일 반납은 연체 0일", "연체되지 않았습니다.", line_with(output[1], "연체"))

output, state, _ = run_new([
    "rent 우산 2 a 12/1",
    "return 우산 1 a 12/2",
])
check("부분 반납 후 재고", "현재 재고: 3개", line_with(output[1], "현재 재고:"))
check("부분 반납 후 남은 수량", 1, state["loans"][0]["quantity"])

section("2-3. 잘못된 입력")

output, state, _ = run_new([
    "rent 보조배터리 0 a 12/1",
    "rent 보조배터리 x a 12/1",
    "rent 보조배터리 1 a 13/45",
    "rent 자전거 1 a 12/1",
    "buy 우산 1 a 12/1",
    "rent 우산 1 a",
    "return 우산 1 a 12/1",
])

check("수량 0 거절", "수량은 1개 이상 입력하세요.", output[0])
check("수량 문자가 아닌 값 거절", "날짜 또는 수량을 올바르게 입력하세요.", output[1])
check("없는 날짜(13/45) 거절", "날짜 또는 수량을 올바르게 입력하세요.", output[2])
check("등록되지 않은 품목 거절", "등록되지 않은 품목입니다.", output[3])
check("없는 동작 거절", "rent 또는 return을 입력하세요.", output[4])
check("인자 수 부족 안내", "입력 형식: rent 품목 수량 사용자 날짜 또는 return 품목 수량 사용자 날짜", output[5])
check("대여 기록 없는 반납 거절", "대여 기록이 없습니다.", output[6])
check("오류만 있을 때 재고 유지", 3, state["stock"]["보조배터리"])

output, state, _ = run_new([
    "rent 우산 2 a 12/1",
    "return 우산 3 a 12/2",
    "return 우산 1 a 2026/11/1",
])
check("대여 수량보다 많은 반납 거절",
      "반납 수량이 대여 수량보다 많습니다. 대여 수량은 2개입니다.", output[1])
check("대여보다 빠른 반납 날짜 거절",
      "반납 날짜가 대여 날짜보다 빠릅니다.", output[2])

section("2-4. 연체료와 상한 5,000원")

output, state, _ = run_new([
    "rent 보조배터리 1 a 1/1",
    "return 보조배터리 1 a 1/12",     # 9일 연체 → 4,500원
    "rent 보조배터리 1 a 1/1",
    "return 보조배터리 1 a 1/13",     # 10일 연체 → 5,000원 경계
    "rent 보조배터리 1 a 1/1",
    "return 보조배터리 1 a 1/19",     # 16일 연체 → 상한 적용
])
check("9일 연체료", "연체료: 4500원", line_with(output[1], "연체료:"))
check("10일 연체료(경계)", "연체료: 5000원", line_with(output[3], "연체료:"))
check("16일 연체료(상한)", "연체료: 5000원", line_with(output[5], "연체료:"))

output, state, _ = run_new([
    "rent 담요 1 m 1/1",
    "return 담요 1 m 1/10",           # 6일 연체 → 1,000원 고정
    "rent 우산 1 j 1/1",
    "return 우산 1 j 1/10",           # 연체료 없음
])
check("담요 연체료 유지", "연체료: 1000원", line_with(output[1], "연체료:"))
check("우산 연체료 유지", "연체료: 0원", line_with(output[3], "연체료:"))

output, state, _ = run_new([
    "rent 담요 3 m 1/1",
    "return 담요 3 m 1/10",           # 3개 × 1,000원
])
check("담요 3개 연체료", "연체료: 3000원", line_with(output[1], "연체료:"))

section("2-5. 변경 구조(Decorator) 확인")

check("보조배터리 규칙이 FeeCap 으로 감싸짐",
      True, isinstance(changed.RULES["보조배터리"], changed.FeeCap))
check("감싼 규칙은 BatteryRule 그대로",
      "BatteryRule", changed.RULES["보조배터리"].inner.__class__.__name__)
check("대여 기간은 감싼 규칙에서 그대로",
      2, changed.RULES["보조배터리"].period)
check("담요는 상한 없이 BlanketRule 사용",
      "BlanketRule", changed.RULES["담요"].__class__.__name__)
check("상한 계산(100일 연체)", 5000, changed.calculate_fee("보조배터리", 100))
check("기존 규칙은 상한 없이 50,000원", 50000, after.RULES["보조배터리"].late_fee(100))
check("상한 데코레이터 재사용(2,000원 상한)", 2000,
      changed.FeeCap(BatteryRule(), 2000).late_fee(100))

section("2-6. 저장 파일")

with tempfile.TemporaryDirectory() as folder:
    path = os.path.join(folder, "state.json")
    state = changed.load_state(path)
    changed.handle_text("rent 우산 1 kim 12/1", state, path)

    saved = changed.load_state(path)
    check("명령 후 JSON 파일 생성", True, os.path.exists(path))
    check("저장된 재고", 3, saved["stock"]["우산"])
    check("저장된 기록 항목", ["due_date", "item", "quantity", "rent_date", "user"],
          sorted(saved["loans"][0].keys()))
    check("다시 불러와도 기한 유지", "2026-12-03", saved["loans"][0]["due_date"])


# ----------------------------------
# 3부. 결과 출력 및 저장
# ----------------------------------

results.append("")
results.append(f"총 검사: {total}건")
results.append(f"실패 {fails}건")
if fails == 0:
    results.append("모든 검사 통과!")

text = "\n".join(results)
print(text)

with open("test_results.txt", "w", encoding="utf-8") as f:
    f.write(text + "\n")

if fails > 0:
    raise AssertionError("검사 실패 항목이 있습니다.")
