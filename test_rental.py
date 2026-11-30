import os
import json
import tempfile

import rental_before as before
import rental_after as after
import rental_changed as changed

fails = 0
total = 0
results = []

def check(name, condition):
    global fails, total
    total += 1
    if condition:
        results.append("[PASS] " + name)
    else:
        fails += 1
        results.append("[FAIL] " + name)

# ----------------------------------
# 1. 개선 전과 개선 후 비교
# ----------------------------------

OLD_TESTS = [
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
      ("rent", "우산", "e", 2)])
]

with tempfile.TemporaryDirectory() as folder:
    for name, commands in OLD_TESTS:
        path1 = os.path.join(folder, "before.json")
        path2 = os.path.join(folder, "after.json")

        result1 = before.run(commands, path1)
        result2 = after.run(commands, path2)

        check(name + " 출력 결과 일치",
              result1 == result2)

        with open(path1, encoding="utf-8") as f:
            data1 = json.load(f)

        with open(path2, encoding="utf-8") as f:
            data2 = json.load(f)

        check(name + " 저장 데이터 일치",
              data1 == data2)

# ----------------------------------
# 2. 기능 변경 후 프로그램 검사
# ----------------------------------

def run_new(commands):
    with tempfile.TemporaryDirectory() as folder:
        path = os.path.join(folder, "state.json")
        state = changed.load_state(path)

        output = []
        for command in commands:
            output.append(
                changed.handle_text(command, state, path)
            )

        return output, state

# 정상 대여 및 반납
output, state = run_new([
    "rent 보조배터리 1 hana 12/1",
    "return 보조배터리 1 hana 12/3"
])

check("정상 대여 처리",
      "대여했습니다" in output[0])

check("정상 반납 처리",
      "반납했습니다" in output[1])

check("반납 후 재고 복구",
      state["stock"]["보조배터리"] == 3)

check("대여 기록 정리",
      len(state["loans"]) == 0)

# 재고보다 많이 대여하는 경우
output, state = run_new([
    "rent 우산 5 hana 12/1"
])

check("재고 초과 대여 거절",
      "현재 재고는 4개" in output[0])

check("재고 초과 시 재고 유지",
      state["stock"]["우산"] == 4)

# 보조배터리 연체료 상한 검사
output, state = run_new([
    "rent 보조배터리 1 a 1/1",
    "return 보조배터리 1 a 1/12",
    "rent 보조배터리 1 a 1/1",
    "return 보조배터리 1 a 1/13",
    "rent 보조배터리 1 a 1/1",
    "return 보조배터리 1 a 1/19"
])

check("연체료 4500원 검사",
      "연체료: 4500원" in output[1])

check("연체료 5000원 경계 검사",
      "연체료: 5000원" in output[3])

check("연체료 최대 5000원 적용",
      "연체료: 5000원" in output[5])

# 다른 품목의 연체료 검사
output, state = run_new([
    "rent 담요 1 m 1/1",
    "return 담요 1 m 1/10",
    "rent 우산 1 j 1/1",
    "return 우산 1 j 1/10"
])

check("담요 연체료 1000원 유지",
      "연체료: 1000원" in output[1])

check("우산 연체료 0원 유지",
      "연체료: 0원" in output[3])

# ----------------------------------
# 3. 검사 결과 출력 및 저장
# ----------------------------------

print("\n".join(results))
print("\n총 검사:", total, "건")
print("실패", fails, "건")

if fails == 0:
    print("모든 검사 통과!")

with open("test_results.txt", "w", encoding="utf-8") as f:
    f.write("\n".join(results))
    f.write(f"\n\n총 검사: {total}건")
    f.write(f"\n실패 {fails}건")

if fails > 0:
    raise AssertionError("검사 실패 항목이 있습니다.")
