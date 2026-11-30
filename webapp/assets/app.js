/* =========================================================
   공유 물품 대여 데스크 — 화면 로직
   서버(Flask)는 rental_changed.py 의 함수를 그대로 호출한다.
   ========================================================= */
const API_PLACEHOLDER = "__PORT_8000__";
const API_BASE = API_PLACEHOLDER.indexOf("__PORT_") === 0 ? "" : API_PLACEHOLDER;

const ICONS = {
  battery: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="7.5" y="2.5" width="9" height="19" rx="2.5"/><path d="M10.5 6.5h3"/><path d="M12.6 9.6l-1.9 3h2.4l-1.6 3"/></svg>`,
  blanket: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3.5 8.5h17v7a2 2 0 0 1-2 2h-13a2 2 0 0 1-2-2z"/><path d="M3.5 11.5h17"/><path d="M7 8.5V6.8A2.3 2.3 0 0 1 9.3 4.5h1.2"/><path d="M15 6.2h1.7"/></svg>`,
  umbrella: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M3 12a9 9 0 0 1 18 0z"/><path d="M3 12c1.4-1.3 2.7-1.3 4 0 1.3-1.3 2.6-1.3 4 0 1.4-1.3 2.7-1.3 4 0 1.3-1.3 2.6-1.3 4 0"/><path d="M12 12v6.6a1.9 1.9 0 0 0 3.8 0"/></svg>`,
};

const $ = (sel) => document.querySelector(sel);

const ui = {
  items: $("#item-grid"),
  stock: $("#stock-list"),
  rules: $("#rules-body"),
  loans: $("#loan-list"),
  loansEmpty: $("#loans-empty"),
  loansCount: $("#loans-count"),
  loanChips: $("#loan-chips"),
  returnHint: $("#return-hint"),
  form: $("#desk-form"),
  submit: $("#submit"),
  quantity: $("#quantity"),
  user: $("#user"),
  date: $("#date"),
  result: $("#result"),
  resultTag: $("#result-tag"),
  resultText: $("#result-text"),
  resultCmd: $("#result-cmd"),
  log: $("#log"),
  logEmpty: $("#log-empty"),
  logCount: $("#log-count"),
  stockTotal: $("#stock-total"),
  todayPill: $("#today-pill"),
  storagePill: $("#storage-pill"),
  reset: $("#reset"),
  toast: $("#toast"),
};

const state = {
  action: "rent",
  item: "보조배터리",
  data: null,
  logs: [],
};

/* ---------------- helpers ---------------- */
const todayISO = () => {
  const d = new Date();
  const off = d.getTimezoneOffset();
  return new Date(d.getTime() - off * 60000).toISOString().slice(0, 10);
};

const fmtMD = (iso) => {
  const [, m, d] = iso.split("-").map(Number);
  return `${m}/${d}`;
};

const daysBetween = (aISO, bISO) => {
  const a = new Date(aISO + "T00:00:00");
  const b = new Date(bISO + "T00:00:00");
  return Math.round((b - a) / 86400000);
};

let toastTimer;
const toast = (msg) => {
  ui.toast.textContent = msg;
  ui.toast.classList.add("is-on");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => ui.toast.classList.remove("is-on"), 2600);
};

const setResult = (tone, tag, text, cmd) => {
  ui.result.dataset.tone = tone;
  ui.resultTag.textContent = tag;
  ui.resultText.textContent = text;
  if (cmd) {
    ui.resultCmd.hidden = false;
    ui.resultCmd.textContent = cmd;
  } else {
    ui.resultCmd.hidden = true;
  }
};

/* ---------------- render ---------------- */
function renderItems() {
  if (!state.data) return;
  ui.items.innerHTML = state.data.items
    .map((it) => {
      const soldout = it.stock <= 0 && state.action === "rent";
      const active = it.name === state.item;
      return `
        <button type="button" class="item${active ? " is-active" : ""}${soldout ? " is-soldout" : ""}"
                data-item="${it.name}" role="radio" aria-checked="${active}" aria-label="${it.name}">
          <span class="item-top">${ICONS[it.tone] || ""}${
            soldout ? `<span class="stock-badge">재고 없음</span>` : `<span class="stock-badge">${it.stock}${it.unit}</span>`
          }</span>
          <span class="item-name">${it.name}</span>
          <span class="item-sub">기한 ${it.period}일 · ${it.fee_text}</span>
        </button>`;
    })
    .join("");
}

function renderStock() {
  if (!state.data) return;
  const totalLeft = state.data.items.reduce((s, it) => s + it.stock, 0);
  const totalAll = state.data.items.reduce((s, it) => s + it.total, 0);
  ui.stockTotal.textContent = `대여 가능 ${totalLeft} / ${totalAll}`;

  ui.stock.innerHTML = state.data.items
    .map((it) => {
      const pct = it.total ? Math.round((it.stock / it.total) * 100) : 0;
      const cls = it.stock === 0 ? "is-empty" : pct <= 34 ? "is-low" : "";
      return `
        <li class="stock-row">
          <span class="stock-name">${ICONS[it.tone] || ""}${it.name}</span>
          <span class="stock-num">${it.stock}<small>${it.unit}</small></span>
          <span class="bar ${cls}"><i style="width:${pct}%"></i></span>
        </li>`;
    })
    .join("");
}

function renderLoans() {
  if (!state.data) return;
  const loans = state.data.loans;
  ui.loansCount.textContent = `${loans.length}건`;
  ui.loansEmpty.hidden = loans.length > 0;

  ui.loans.innerHTML = loans
    .map((l) => {
      let badge = `<span class="badge badge-ok">D-${Math.max(0, daysBetween(state.data.today, l.due_date))}</span>`;
      if (l.late_days > 0) {
        badge = `<span class="badge badge-late">연체 ${l.late_days}일</span>`;
      } else if (daysBetween(state.data.today, l.due_date) === 0) {
        badge = `<span class="badge badge-due">오늘까지</span>`;
      }
      const fee = l.late_days > 0 ? ` · 예상 연체료 ${l.expected_fee.toLocaleString("ko-KR")}원` : "";
      return `
        <li class="loan">
          <span class="loan-user">${l.user}<span>${l.item} ${l.quantity}개</span></span>
          ${badge}
          <span class="loan-dates">${fmtMD(l.rent_date)} 대여 · ${fmtMD(l.due_date)} 반납 기한${fee}</span>
        </li>`;
    })
    .join("");

  ui.loanChips.innerHTML = loans.length
    ? loans
        .map(
          (l) =>
            `<button type="button" class="chip" data-user="${l.user}" data-item="${l.item}">
               <b>${l.user}</b> · ${l.item} ${l.quantity}개 · ${fmtMD(l.due_date)} 기한
             </button>`
        )
        .join("")
    : `<span class="empty">반납할 대여 기록이 없습니다.</span>`;
}

function renderRules() {
  if (!state.data) return;
  ui.rules.innerHTML = state.data.items
    .map(
      (it) => `
      <tr>
        <td><span class="item-cell">${ICONS[it.tone] || ""}${it.name}</span></td>
        <td class="period">${it.period}일</td>
        <td>${it.fee_text}</td>
      </tr>`
    )
    .join("");
}

function renderLogs() {
  ui.logCount.textContent = `${state.logs.length}건`;
  ui.logEmpty.hidden = state.logs.length > 0;
  ui.log.innerHTML = state.logs
    .map(
      (l) => `
      <li class="${l.ok ? "is-ok" : "is-err"}">
        <span class="log-time">${l.time}</span>
        <div class="log-body"><code>${l.cmd}</code><p>${l.message}</p></div>
      </li>`
    )
    .join("");
}

function renderAll() {
  renderItems();
  renderStock();
  renderLoans();
  renderRules();
}

/* ---------------- server ---------------- */
async function api(path, options) {
  const res = await fetch(API_BASE + path, Object.assign({ headers: { "Content-Type": "application/json" } }, options));
  if (!res.ok && res.status >= 500) throw new Error("server");
  return res.json();
}

async function loadState() {
  try {
    const data = await api("/api/state");
    state.data = data;
    ui.todayPill.textContent = `오늘 ${fmtMD(data.today)}`;
    ui.storagePill.textContent = data.state_file;
    renderAll();
  } catch (err) {
    ui.result.dataset.tone = "err";
    ui.resultTag.textContent = "연결 실패";
    ui.resultText.textContent =
      "서버에 연결하지 못했습니다.\n터미널에서 python webapp/app.py 를 실행한 뒤 이 페이지를 새로고침하세요.";
  }
}

/* ---------------- events ---------------- */
function setAction(action) {
  state.action = action;
  document.querySelectorAll(".seg").forEach((b) => {
    const on = b.dataset.action === action;
    b.classList.toggle("is-active", on);
    b.setAttribute("aria-selected", String(on));
  });
  ui.submit.dataset.mode = action;
  ui.submit.querySelector(".submit-label").textContent = action === "rent" ? "대여 처리" : "반납 처리";
  ui.returnHint.hidden = action !== "return";
  renderItems();
  if (action === "return") {
    setResult("idle", "반납", "대여 중인 기록 중 하나를 고르면 사용자와 품목이 채워집니다.");
  } else {
    setResult("idle", "안내", "품목과 사용자, 날짜를 입력하고 대여 처리를 누르세요.");
  }
}

ui.items.addEventListener("click", (e) => {
  const btn = e.target.closest(".item");
  if (!btn) return;
  state.item = btn.dataset.item;
  renderItems();
});

ui.loanChips.addEventListener("click", (e) => {
  const chip = e.target.closest(".chip");
  if (!chip) return;
  state.item = chip.dataset.item;
  ui.user.value = chip.dataset.user;
  renderItems();
  ui.quantity.focus();
});

document.querySelectorAll(".seg").forEach((b) => b.addEventListener("click", () => setAction(b.dataset.action)));

document.querySelectorAll(".step").forEach((b) =>
  b.addEventListener("click", () => {
    const next = Math.min(99, Math.max(1, Number(ui.quantity.value || 1) + Number(b.dataset.step)));
    ui.quantity.value = next;
  })
);

ui.form.addEventListener("submit", async (e) => {
  e.preventDefault();
  const user = ui.user.value.trim();
  if (!user) {
    ui.user.focus();
    toast("사용자 이름을 입력하세요");
    return;
  }
  if (!ui.date.value) {
    ui.date.focus();
    toast("날짜를 선택하세요");
    return;
  }

  ui.submit.disabled = true;
  try {
    const payload = {
      action: state.action,
      item: state.item,
      quantity: Number(ui.quantity.value || 1),
      user,
      date: ui.date.value,
    };
    const data = await api("/api/command", { method: "POST", body: JSON.stringify(payload) });
    const message = data.message || "";
    let tone = "err";
    let tag = "거절";
    if (data.ok) {
      tone = "ok";
      tag = state.action === "rent" ? "대여 완료" : "반납 완료";
    } else if (message.indexOf("재고") >= 0) {
      tone = "warn";
      tag = "재고 부족";
    }

    setResult(tone, tag, message, data.command);
    state.data = data.state;
    renderAll();

    const now = new Date();
    const time = `${String(now.getHours()).padStart(2, "0")}:${String(now.getMinutes()).padStart(2, "0")}`;
    state.logs.unshift({ time, cmd: data.command || "", message, ok: Boolean(data.ok) });
    renderLogs();

    toast(data.ok ? "처리되었습니다 · JSON에 저장됨" : "처리되지 않았습니다");
  } catch (err) {
    setResult("err", "연결 실패", "서버에 연결하지 못했습니다. python webapp/app.py 가 실행 중인지 확인하세요.");
  } finally {
    ui.submit.disabled = false;
  }
});

let resetArmed = false;
let resetTimer;
ui.reset.addEventListener("click", async () => {
  if (!resetArmed) {
    resetArmed = true;
    ui.reset.textContent = "한 번 더 누르면 초기화";
    ui.reset.style.color = "#99392b";
    ui.reset.style.borderColor = "#dfb9ae";
    resetTimer = setTimeout(() => {
      resetArmed = false;
      ui.reset.textContent = "초기 상태로";
      ui.reset.style.color = "";
      ui.reset.style.borderColor = "";
    }, 3200);
    return;
  }
  clearTimeout(resetTimer);
  resetArmed = false;
  ui.reset.textContent = "초기 상태로";
  ui.reset.style.color = "";
  ui.reset.style.borderColor = "";
  try {
    const data = await api("/api/reset", { method: "POST" });
    state.data = data.state;
    state.logs = [];
    renderAll();
    renderLogs();
    setResult("idle", "안내", "재고와 대여 기록을 처음 상태로 되돌렸습니다.\n저장 파일(rental_state.json)도 함께 초기화되었습니다.");
    toast("초기 상태로 되돌렸습니다");
  } catch (err) {
    toast("초기화에 실패했습니다");
  }
});

/* ---------------- boot ---------------- */
ui.date.value = todayISO();
loadState();
