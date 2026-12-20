"use strict";

const $ = id => document.getElementById(id);
const api = window.API_BASE.replace(/\/+$/, "");
const archiveKey = "vpk7.excel.archive.v1";
const rubFormat = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const numberFormat = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 3 });
const rateFormat = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 8 });
const localDateFormat = new Intl.DateTimeFormat("sv-SE", {
  timeZone: "Europe/Moscow", year: "numeric", month: "2-digit", day: "2-digit",
});

let file = null;
let pending = [];
let busy = false;
let archive = { lastId: 0, quotes: [] };
let detailQuote = null;
let returnToDetail = false;
const selected = new Set();

function element(tag, text = "", className = "") {
  const node = document.createElement(tag);
  node.className = className;
  node.textContent = text;
  return node;
}

function button(label, action, kind = "secondary") {
  const node = element("button", label, "button small " + kind);
  node.type = "button";
  node.addEventListener("click", action);
  return node;
}

const money = value => rubFormat.format(value) + "\u00a0руб.";
const percent = value => value == null ? "—" : numberFormat.format(value) + "%";
const dateText = value => value ? value.slice(0, 10).split("-").reverse().join(".") : "—";

function signed(value, format = money) {
  return element("strong", format(value), "cell-number " + (value < 0 ? "bad" : value > 0 ? "good" : ""));
}

function table(title, headings, dataRows) {
  const wrap = element("div", "", "table-wrap");
  const grid = document.createElement("table");
  grid.setAttribute("aria-label", title);
  const head = grid.createTHead().insertRow();
  for (const label of headings) {
    const th = element("th", label);
    th.scope = "col";
    head.append(th);
  }
  const body = grid.createTBody();
  for (const cells of dataRows) {
    const row = body.insertRow();
    for (const content of cells) {
      const cell = row.insertCell();
      if (content instanceof HTMLElement) cell.append(content);
      else cell.textContent = content;
    }
  }
  wrap.append(grid);
  return wrap;
}

function message(id, text, isError = false) {
  const box = $(id);
  box.hidden = !text;
  box.textContent = text;
  if (id === "save-status") box.className = "message " + (isError ? "error" : "info");
}

function updateButtons() {
  $("choose").disabled = busy;
  $("rate-date").disabled = busy;
  $("show-rates").disabled = busy;
  $("analyze-file").disabled = busy || !file;
  $("file").disabled = busy;
}

async function request(path, options = {}, input = null) {
  let response;
  try {
    response = await fetch(api + path, { ...options, signal: AbortSignal.timeout(70000) });
  } catch {
    throw new Error("Нет связи с API. Проверь запуск сервера и адрес в config.js.");
  }
  let result;
  try {
    result = await response.json();
  } catch {
    throw new Error("HTTP " + response.status + ". Сервер вернул ответ в другом формате.");
  }
  const method = options.method || "GET";
  $("trace-title").textContent = method + " " + path + " · HTTP " + response.status + " · Запрос и ответ";
  $("trace-data").textContent = JSON.stringify({ request: input, response: result }, null, 2);
  $("trace").hidden = false;
  $("trace").open = false;
  if (!response.ok) throw new Error("HTTP " + response.status + ". " + (result.detail || "Ошибка сервера."));
  return result;
}

async function checkApi() {
  const badge = $("api-status");
  try {
    const response = await fetch(api + "/", { signal: AbortSignal.timeout(10000) });
    if (!response.ok || !(await response.json()).message) throw new Error();
    badge.className = "online";
    badge.textContent = "API доступен";
  } catch {
    badge.className = "offline";
    badge.textContent = "API недоступен";
  }
}

async function withRequest(action) {
  if (busy || !$("rate-date").reportValidity()) return;
  busy = true;
  updateButtons();
  message("upload-error", "");
  message("rate-info", "");
  $("trace").hidden = true;
  try {
    await action();
  } catch (error) {
    message("rate-info", "");
    message("upload-error", error.message);
  } finally {
    busy = false;
    updateButtons();
  }
}

function rateSummary(data) {
  if (!data.rate_date) return "Все закупки в рублях.";
  const rates = Object.entries(data.rates).sort(([a], [b]) => a.localeCompare(b))
    .filter(([code]) => code !== "RUB")
    .map(([code, value]) => code + "  " + rateFormat.format(value) + "\u00a0руб.");
  return "Курсы Банка России на " + dateText(data.rate_date) + ". " + rates.join("  ·  ");
}

function selectFile(nextFile) {
  if (busy || !nextFile) return;
  message("upload-error", "");
  message("rate-info", "");
  $("trace").hidden = true;
  $("preview").hidden = true;
  pending = [];
  if (!nextFile.name.toLowerCase().endsWith(".xlsx") || nextFile.size > 2 * 1024 * 1024) {
    file = null;
    $("file").value = "";
    $("file-label").textContent = "Перетащи файл сюда";
    message("upload-error", "Выбери книгу Excel в формате .xlsx размером до 2 МиБ.");
  } else {
    file = nextFile;
    $("file-label").textContent = file.name;
  }
  updateButtons();
}

function resetSelection() {
  selected.clear();
  $("comparison").hidden = true;
}

function loadArchive() {
  const serialized = localStorage.getItem(archiveKey);
  if (!serialized) return { lastId: 0, quotes: [] };
  const saved = JSON.parse(serialized);
  if (!Array.isArray(saved.quotes) || !Number.isSafeInteger(saved.lastId)) {
    throw new Error("Не удалось прочитать архив этого браузера.");
  }
  return saved;
}

function refreshArchive() {
  try {
    archive = loadArchive();
    message("storage-error", "");
  } catch {
    message("storage-error", "Не удалось прочитать архив. Для восстановления пересчитай исходный файл Excel.");
  }
  resetSelection();
  renderArchive();
}

function saveAll() {
  if (pending.length === 0) return;
  try {
    const latest = loadArchive();
    const additions = pending.map((quote, i) => ({ ...quote, id: latest.lastId + i + 1 }));
    const saved = { lastId: latest.lastId + additions.length, quotes: [...additions, ...latest.quotes] };
    localStorage.setItem(archiveKey, JSON.stringify(saved));
    archive = saved;
    $("save-all").disabled = true;
    message("save-status", "Сохранено КП: " + additions.length + ". Открой «Архив и сравнение КП».");
  } catch {
    message("save-status", "Не удалось сохранить КП в браузере. Результаты расчёта остались на экране.", true);
  }
}

function deleteQuote(quote) {
  if (!window.confirm("Удалить КП №" + quote.id + " из архива этого браузера?")) return;
  try {
    const latest = loadArchive();
    latest.quotes = latest.quotes.filter(saved => saved.id !== quote.id);
    localStorage.setItem(archiveKey, JSON.stringify(latest));
    archive = latest;
    selected.delete(quote.id);
    $("comparison").hidden = true;
    renderArchive();
  } catch {
    message("storage-error", "Не удалось удалить КП из архива.");
  }
}

function quoteLabel(quote) {
  return (quote.id ? "КП №" + quote.id + " — " : "") + quote.name;
}

function renderPreview(data) {
  const created = new Date().toISOString();
  pending = data.quotes.map(quote => {
    const codes = new Set(quote.items.map(item => item.currency));
    return {
      ...quote,
      created,
      basis: data.basis,
      rate_date: [...codes].some(code => code !== "RUB") ? data.rate_date : null,
      rates: Object.fromEntries(Object.entries(data.rates).filter(([code]) => codes.has(code))),
    };
  });
  const rows = pending.map(quote => [
    element("span", quote.name, "cell-name"), quote.customer || "—", quote.items.length,
    element("span", money(quote.revenue), "cell-number"), signed(quote.profit),
    percent(quote.margin), quote.status, button("Просмотр", () => showDetails(quote)),
  ]);
  $("preview-table").replaceChildren(table("Расчёт загруженных КП",
    ["Предложение", "Заказчик", "Позиций", "Выручка", "Прибыль", "Маржинальность", "Статус", "Действия"], rows));
  $("preview-basis").textContent = data.basis === "minimum"
    ? "Прежний шаблон. Анализ и печать используют минимальную цену продажи."
    : "Выручка рассчитана с учётом скидки по каждому КП.";
  $("save-all").disabled = false;
  message("save-status", "");
  $("preview").hidden = false;
}

function renderSelection() {
  $("selection").textContent = "Выбрано: " + selected.size + " / " + archive.quotes.length;
  $("compare").disabled = selected.size < 2;
}

function renderArchive() {
  if (!archive.quotes.length) {
    $("saved-table").replaceChildren(element("p", "Загрузи Excel и нажми «Сохранить КП в архив».", "empty"));
    renderSelection();
    return;
  }
  const rows = archive.quotes.map(quote => {
    const check = document.createElement("input");
    check.type = "checkbox";
    check.checked = selected.has(quote.id);
    check.setAttribute("aria-label", "Выбрать " + quoteLabel(quote));
    check.addEventListener("change", () => {
      if (check.checked) selected.add(quote.id);
      else selected.delete(quote.id);
      $("comparison").hidden = true;
      renderSelection();
    });
    const actions = element("div", "", "actions");
    actions.append(button("Просмотр", () => showDetails(quote)),
      button("Печать", () => showPrint(quote)), button("Удалить", () => deleteQuote(quote), "danger"));
    return [
      check, element("span", quoteLabel(quote), "cell-name"), quote.customer || "—",
      dateText(localDateFormat.format(new Date(quote.created))),
      element("span", money(quote.revenue), "cell-number"), signed(quote.profit),
      percent(quote.margin), quote.currency_risk, quote.status, actions,
    ];
  });
  $("saved-table").replaceChildren(table("Архив КП",
    ["Выбор", "Предложение", "Заказчик", "Дата", "Выручка", "Прибыль", "Маржа", "Валютный риск", "Статус", "Действия"], rows));
  renderSelection();
}

function metric(label, value, className = "") {
  const box = element("div", "", "metric");
  box.append(element("span", label), element("strong", value, className));
  return box;
}

function listOf(items, className = "conclusions") {
  const list = element("ul", "", className);
  for (const item of items) list.append(element("li", item));
  return list;
}

function showDetails(quote) {
  detailQuote = quote;
  $("detail-title").textContent = quoteLabel(quote);
  const panel = $("detail-body");
  const metrics = element("div", "", "metrics");
  metrics.append(
    metric("Выручка", money(quote.revenue)), metric("Себестоимость", money(quote.cost)),
    metric("Прибыль", money(quote.profit), quote.profit < 0 ? "bad" : "good"),
    metric("Маржинальность", percent(quote.margin)),
    metric("Скидка", percent(quote.discount)), metric("Доп. расходы", money(quote.overhead)),
    metric("Целевая маржинальность", percent(quote.target_margin)), metric("Статус", quote.status),
  );
  panel.replaceChildren(
    element("p", quote.customer ? "Заказчик — " + quote.customer : "Заказчик не указан", "hint"),
    element("p", rateSummary(quote), "hint"),
    metrics,
  );
  if (quote.basis === "minimum") {
    panel.append(element("p", "Расчёт выполнен по минимальным ценам продажи.", "hint"));
  }
  const legacy = quote.basis === "minimum";
  const itemRows = quote.items.map(line => [
    element("span", line.product, "cell-name"), numberFormat.format(line.quantity),
    numberFormat.format(line.purchase_price) + " " + line.currency, money(line.purchase_total),
    legacy && line.sale_max !== null && line.sale_max !== line.sale_price
      ? money(line.sale_price) + " – " + money(line.sale_max) : money(line.sale_price),
    money(line.sale_total), signed(line.gross_profit),
  ]);
  panel.append(element("h3", "Товарные позиции"),
    table("Позиции КП", ["Наименование", "Количество", "Закупка за ед.", "Сумма закупки",
      legacy ? "Цена продажи за ед., диапазон" : "Продажа за ед.",
      legacy ? "Продажа по мин. цене" : "Продажа до скидки", "Прибыль позиции"], itemRows),
    element("p", "Прибыль позиции показана до общей скидки и дополнительных расходов.", "hint"),
    element("h3", "Валютные сценарии"),
    table("Валютные сценарии", ["Рост курса", "Себестоимость", "Прибыль", "Маржинальность"],
      quote.scenarios.map(s => ["+" + s.growth + "%", money(s.cost), signed(s.profit), percent(s.margin)])),
    element("p", "Валютный риск — " + quote.currency_risk, "hint"),
    element("h3", "Рекомендации"),
  );
  const recommendations = [];
  if (quote.required_increase > 0) {
    recommendations.push("Увеличить выручку минимум на " + money(quote.required_increase) +
      " для целевой маржинальности при текущих расходах.");
  } else {
    recommendations.push("Целевая маржинальность достигнута.");
  }
  recommendations.push(quote.max_discount === null
    ? "Для целевой маржинальности нужна более высокая цена продажи или меньшие расходы."
    : "Максимальная скидка при целевой маржинальности — " + percent(quote.max_discount) + ".");
  if (quote.currency_limit !== null && quote.currency_limit > 0) {
    recommendations.push("Расчётный запас до безубыточности при росте курса — " +
      percent(quote.currency_limit) + ".");
  }
  panel.append(listOf(recommendations));
  $("quote-detail").showModal();
}

function stressProfit(quote) {
  return quote.scenarios.find(s => s.growth === 20).profit;
}

function chart(heading, list, getValue, format) {
  const block = element("section", "", "card chart");
  block.append(element("h3", heading));
  const scale = Math.max(1, ...list.map(quote => Math.abs(getValue(quote) ?? 0)));
  for (const quote of list) {
    const value = getValue(quote);
    const row = element("div", "", "chart-row");
    const label = element("div", "", "chart-label");
    label.append(element("span", quoteLabel(quote)), signed(value, format));
    const track = element("div", "", "chart-track");
    track.setAttribute("aria-hidden", "true");
    const width = Math.abs(value ?? 0) / scale * 50;
    const bar = element("div", "", "bar" + (value < 0 ? " negative" : ""));
    bar.style.width = width + "%";
    bar.style.left = (value < 0 ? 50 - width : 50) + "%";
    track.append(bar);
    row.append(label, track);
    block.append(row);
  }
  return block;
}

function compareQuotes() {
  const list = archive.quotes.filter(quote => selected.has(quote.id))
    .sort((a, b) => b.profit - a.profit || (b.margin ?? -Infinity) - (a.margin ?? -Infinity));
  if (list.length < 2) return;
  const panel = $("comparison");
  const rows = list.map(quote => [
    element("span", quoteLabel(quote), "cell-name"), dateText(quote.rate_date),
    element("span", money(quote.revenue), "cell-number"),
    element("span", money(quote.cost), "cell-number"), signed(quote.profit),
    signed(quote.margin, percent), signed(stressProfit(quote)), quote.currency_risk,
  ]);
  const numbers = element("section", "", "card");
  numbers.append(element("h2", "Сравнение экономических показателей"),
    table("Экономические показатели", ["Предложение", "Дата курса", "Выручка", "Себестоимость",
      "Прибыль", "Маржа", "Прибыль при росте курса на 20%", "Валютный риск"], rows));
  const charts = element("div", "", "charts");
  charts.append(chart("Сравнение прибыли", list, q => q.profit, money),
    chart("Сравнение маржинальности", list, q => q.margin, percent),
    chart("Прибыль при росте курса на 20%", list, stressProfit, money));

  const names = quotes => quotes.map(quoteLabel).join(", ");
  const best = list[0].profit;
  const definedMargins = list.filter(q => q.margin !== null);
  const stable = list.filter(q => stressProfit(q) > 0);
  const losses = list.filter(q => q.profit < 0);
  const belowTarget = list.filter(q => !q.target_met);
  const conclusions = [
    "Наибольшая прибыль — " + names(list.filter(q => q.profit === best)) + ", " + money(best) + ".",
  ];
  if (definedMargins.length) {
    const bestMargin = Math.max(...definedMargins.map(q => q.margin));
    conclusions.push("Наибольшая маржинальность — " +
      names(definedMargins.filter(q => q.margin === bestMargin)) + ", " + percent(bestMargin) + ".");
  }
  conclusions.push(stable.length ? "Сохраняют прибыль в сценарии роста курсов на 20% — " + names(stable) + "."
    : "В сценарии роста курсов на 20% ни одно КП не сохраняет прибыль.");
  conclusions.push(losses.length ? "Убыточные предложения — " + names(losses) + "." : "Все предложения без убытка.");
  if (belowTarget.length) conclusions.push("Ниже целевой маржинальности — " + names(belowTarget) + ".");
  const analysis = element("section", "", "card");
  analysis.append(element("h2", "Аналитическое заключение"), listOf(conclusions));
  if (new Set(list.map(q => q.rate_date).filter(Boolean)).size > 1) {
    analysis.append(element("p", "Цены рассчитаны по курсам на разные даты. Учитывай это при сравнении.", "hint"));
  }
  panel.replaceChildren(element("h2", "Результаты сравнительного анализа", "compare-heading"), numbers, charts, analysis);
  panel.hidden = false;
  panel.scrollIntoView({ block: "start" });
}

function showPrint(quote) {
  returnToDetail = $("quote-detail").open;
  if (returnToDetail) $("quote-detail").close();
  const totals = element("dl", "", "print-totals");
  function addTotal(label, value, highlight = false) {
    const row = element("div", "", highlight ? "total" : "");
    row.append(element("dt", label), element("dd", money(value)));
    totals.append(row);
  }
  addTotal("Стоимость товаров", quote.sale_total);
  addTotal("Скидка (" + percent(quote.discount) + ")", quote.discount_amount);
  addTotal("Итого к оплате", quote.revenue, true);
  const doc = $("print-document");
  doc.replaceChildren(element("h1", "Коммерческое предложение"),
    element("p", (quote.id ? "№ " + quote.id + " от " : "") +
      dateText(localDateFormat.format(new Date(quote.created))), "hint"),
    element("hr"), element("p", "Заказчик — " + (quote.customer || "—")),
    element("p", "Предмет предложения — " + quote.name),
    table("Коммерческое предложение", ["№", "Наименование товара", "Количество", "Цена за ед.", "Сумма"],
      quote.items.map((line, i) => [i + 1, line.product, numberFormat.format(line.quantity),
        money(line.sale_price), money(line.sale_total)])),
    totals, element("p", "Цены указаны без НДС.", "hint"));
  $("workspace").hidden = true;
  $("print-view").hidden = false;
  window.scrollTo(0, 0);
  $("print").focus();
}

function showPage() {
  const page = location.hash === "#archive" ? "archive" : "upload";
  $("workspace").hidden = false;
  $("print-view").hidden = true;
  $("upload").hidden = page !== "upload";
  $("archive").hidden = page !== "archive";
  $("page-title").textContent = page === "archive" ? "Архив и сравнение КП" : "Загрузка коммерческих предложений";
  $("page-subtitle").textContent = page === "archive"
    ? "Выбери несколько КП и сравни их прибыль, маржинальность и валютный риск."
    : "Загрузи файл с позициями, чтобы рассчитать прибыль и валютный риск.";
  for (const tab of document.querySelectorAll("[data-view]")) {
    if (tab.dataset.view === page) tab.setAttribute("aria-current", "page");
    else tab.removeAttribute("aria-current");
  }
  if (page === "archive") refreshArchive();
  window.scrollTo(0, 0);
}

$("swagger").href = api + "/docs";
const today = localDateFormat.format(new Date());
$("rate-date").value = today;
$("rate-date").max = today;
$("choose").onclick = () => $("file").click();
$("file").onchange = e => selectFile(e.target.files[0]);
$("drop-zone").ondragover = e => {
  e.preventDefault();
  if (!busy) $("drop-zone").classList.add("dragging");
};
$("drop-zone").ondragleave = () => $("drop-zone").classList.remove("dragging");
$("drop-zone").ondrop = e => {
  e.preventDefault();
  $("drop-zone").classList.remove("dragging");
  selectFile(e.dataTransfer.files[0]);
};
$("show-rates").onclick = () => withRequest(async () => {
  const day = $("rate-date").value;
  message("rate-info", "Получаем курсы Банка России…");
  message("rate-info", rateSummary(await request("/api/rates?on_date=" + day, {}, { on_date: day })));
});
$("import-form").onsubmit = e => {
  e.preventDefault();
  if (!file) return;
  withRequest(async () => {
    pending = [];
    $("preview").hidden = true;
    message("rate-info", "Читаем Excel и рассчитываем КП…");
    const day = $("rate-date").value;
    const data = new FormData();
    data.append("file", file);
    const result = await request("/api/analyze-excel?on_date=" + day,
      { method: "POST", body: data }, { file: file.name, on_date: day });
    renderPreview(result);
    message("rate-info", rateSummary(result));
  });
};
$("save-all").onclick = saveAll;
$("refresh").onclick = refreshArchive;
$("compare").onclick = compareQuotes;
$("detail-close").onclick = () => $("quote-detail").close();
$("detail-print").onclick = () => showPrint(detailQuote);
$("print").onclick = () => window.print();
$("print-back").onclick = () => {
  $("workspace").hidden = false;
  $("print-view").hidden = true;
  if (returnToDetail) $("quote-detail").showModal();
};
for (const tab of document.querySelectorAll("[data-view]")) {
  tab.onclick = () => { location.hash = tab.dataset.view; };
}
window.addEventListener("hashchange", showPage);
window.addEventListener("storage", event => {
  if ((event.key === archiveKey || event.key === null) && !$("archive").hidden) refreshArchive();
});
showPage();
checkApi();
