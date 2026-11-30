"""[구조 개선 전] 공유 물품 대여 프로그램 - 한 함수에 모든 규칙이 들어 있는 기본 버전.

입력 : 명령 목록 [(동작, 품목, 사용자, 날짜), ...]  동작은 "rent"(대여) 또는 "return"(반납)
처리 : 입력 검사 -> 재고 검사 -> 품목별 기한/연체료 계산(if/elif)
저장 : JSON 파일(재고와 대여 기록)을 명령이 성공할 때마다 저장
출력 : 명령마다 결과 문자열 1개
"""
import json
import os

STOCK = {"보조배터리": 3, "담요": 5, "우산": 4}


def run(commands, path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            state = json.load(f)
    else:
        state = {"stock": dict(STOCK), "loans": []}

    results = []
    for cmd in commands:
        # ---- 입력 검사 ----
        if not isinstance(cmd, (tuple, list)) or len(cmd) != 4:
            results.append("ERR 잘못된 입력")
            continue
        action, item, user, day = cmd
        if (action not in ("rent", "return") or not isinstance(user, str)
                or user.strip() == "" or not isinstance(day, int)
                or isinstance(day, bool) or day < 0):
            results.append("ERR 잘못된 입력")
            continue
        if item not in state["stock"]:
            results.append("ERR 알 수 없는 품목")
            continue

        if action == "rent":
            if state["stock"][item] <= 0:
                results.append("ERR 재고 없음")
                continue
            # 품목별 대여 기간 (품목이 늘면 elif가 계속 늘어남)
            if item == "보조배터리":
                due = day + 2
            elif item == "담요":
                due = day + 3
            elif item == "우산":
                due = day + 2
            state["stock"][item] -= 1
            state["loans"].append({"item": item, "user": user, "due": due})
            results.append(f"OK 대여 {item} {user} 기한 {due}일차")
        else:
            loan = None
            for l in state["loans"]:
                if l["item"] == item and l["user"] == user:
                    loan = l
                    break
            if loan is None:
                results.append("ERR 대여 기록 없음")
                continue
            late = max(0, day - loan["due"])
            # 품목별 연체료 (같은 if/elif가 한 번 더 등장)
            if item == "보조배터리":
                fee = late * 500
            elif item == "담요":
                fee = 1000 if late > 0 else 0
            elif item == "우산":
                fee = 0
            state["loans"].remove(loan)
            state["stock"][item] += 1
            results.append(f"OK 반납 {item} {user} 연체 {late}일 연체료 {fee}원")

        # ---- 저장: 값이 바뀐(성공한) 명령 직후 ----
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, sort_keys=True, indent=1)
    return results
