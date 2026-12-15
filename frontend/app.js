// В браузере только ввод и отображение. Все деньги и рейтинг рассчитывает Python.
const byId = id => document.getElementById(id);
const base = window.API_BASE.replace(/\/+$/, "");
const form = byId("form"), rows = byId("rows"), day = byId("day");
const out = byId("out"), info = byId("info");
const tabs = {
  compare: ["Сравнение КП","Сравнить КП"],
  calculate: ["Расчёт одного КП","Рассчитать"],
  fx: ["Сравнение в рублях","Сравнить по курсу ЦБ"],
  upload: ["Сравнение из Excel","Загрузить и рассчитать"]
};
let mode = "compare", busy = false;
byId("docs").href = base + "/docs";

function node(tag, text, cls="") {
  const item = document.createElement(tag);
  item.textContent = text;
  item.className = cls;
  return item;
}

function clearResult() {
  info.hidden = true;
  out.hidden = byId("error").hidden = byId("trace").hidden = true;
  byId("trace").open = false;
}
function showError(message) {
  byId("error").textContent = message;
  byId("error").hidden = false;
  out.hidden = true;
}
function lock(value) {
  busy = value;
  byId("fields").disabled = value;
  document.querySelectorAll("nav button").forEach(b => b.disabled = value);
  byId("submit").textContent = value ? "Запрос…" : tabs[mode][1];
}

async function request(path, body) {
  const isFile = body instanceof FormData;
  const config = {method: body ? "POST" : "GET", signal: AbortSignal.timeout(70000)};
  if (isFile) config.body = body;
  else if (body) {
    config.headers = {"Content-Type":"application/json"};
    config.body = JSON.stringify(body);
  }
  let response;
  try {response = await fetch(base + path, config);}
  catch {
    throw Error("Нет связи с основным API. Проверь запуск сервера, адрес в config.js и разрешённые адреса CORS.");
  }
  let data;
  try {data = await response.json();}
  catch {throw Error("HTTP " + response.status + " · Сервер вернул ответ не в формате JSON.");}
  if (path !== "/") {
    byId("trace").hidden = false;
    byId("summary").textContent = config.method + " " + path + " · HTTP " + response.status + " · Запрос и ответ";
    byId("json").textContent = JSON.stringify({request:isFile ? body.get("file").name : body ?? null, response:data},null,2);
  }
  if (!response.ok) throw Error("HTTP " + response.status + " · " + (data.detail || "Ошибка сервера"));
  return data;
}

async function statusCheck() {
  const status = byId("status");
  try {
    await request("/");
    status.textContent = "API доступен";
    status.className = "online";
  } catch {
    status.textContent = "API недоступен";
    status.className = "offline";
  }
}
function showRates(data) {
  info.hidden=false;
  if (!data.rate_date) {
    info.textContent="Все цены в RUB. Запрос в Банк России не потребовался.";
    return;
  }
  const date = data.rate_date.split("-").reverse().join(".");
  const lines=Object.entries(data.rates).filter(([code])=>code!=="RUB")
    .map(([code,n])=>code+" = "+n.toLocaleString("ru-RU",{maximumFractionDigits:8}));
  info.textContent="Банк России, "+date+" · Рублей за единицу · "+lines.join(" · ");
}
byId("rates").onclick=async()=>{
  if (!day.reportValidity()) return;
  clearResult();
  info.hidden=true;
  lock(true);
  try {showRates(await request("/api/rates?on_date="+day.value));}
  catch(e) {showError(e.message);}
  finally {lock(false);statusCheck();}
};

const fmt = new Intl.NumberFormat("ru-RU",{maximumFractionDigits:2});
const money = x=>fmt.format(x)+" руб.";
const percent = x=>x===null?"не определена":fmt.format(x)+" %";
// Карточка предложения содержит название и независимый список его товарных строк.
const metals = [
  ["Баббит Б83", 2500, 2800, 3000, 100],
  ["Пруток латунный", 900, 1100, 1300, 50],
  ["Лист медный", 1200, 1400, 1600, 200]
];
const examples = {
  calculate: [{name:"КП №1", items:metals}],
  compare: [
    {name:"КП №1", items:metals},
    {name:"КП №2", items:metals.map(([n,c,a,b,q],i)=>[n,[2350,1150,1150][i],a,b,q])}
  ],
  classic: [
    {name:"КП №1",items:[["Товар",1000,1200,1500,2]]},
    {name:"КП №2",items:[["Товар",900,1150,1300,2]]},
    {name:"КП №3",items:[["Товар",1000,900,1700,2]]}
  ],
  fx: [
    {name:"КП №1",currency:"RUB",items:[["Товар",1000,1200,1500,2]]},
    {name:"КП №2",currency:"USD",items:[["Товар",9,10.5,13,2]]},
    {name:"КП №3",currency:"KZT",items:[["Товар",5000,4500,8500,2]]}
  ]
};
const keys = ["name","purchase_price","sale_min","sale_max","quantity"];
const titles = ["Наименование","Закупка / ед.","Мин. продажа","Макс. продажа","Кол-во"];
const drafts = {};
function countLabel(n) {
  if(n%100>=11 && n%100<=14) return n+" позиций";
  return n+(n%10===1?" позиция":n%10>=2 && n%10<=4?" позиции":" позиций");
}
function button(label,cls,action) {
  const b=node("button",label,cls);
  b.type="button";
  b.onclick=action;
  return b;
}
function updateButtons() {
  byId("add").disabled=rows.children.length>=100;
  for (const card of rows.children) {
    card.querySelector(".deleteDoc").hidden=rows.children.length<=2;
    card.querySelector(".copyDoc").hidden=mode==="calculate" || rows.children.length>=100;
  }
}
function updateCard(card) {
  const list=card.querySelector(".products");
  const count=list.children.length;
  card.querySelector(".counter").textContent=countLabel(count);
  card.querySelector(".addLine").disabled=count>=100;
  card.querySelector(".caption").textContent=card.querySelector(".docTitle").value.trim()||"Новое КП";
  card.querySelector(".excerpt").textContent=Array.from(list.children)
    .map(line=>line.querySelector("input").value.trim()).filter(Boolean).join("  ·  ");
  list.querySelectorAll(".remove").forEach((b,i)=>{
    b.hidden=count===1;
    b.setAttribute("aria-label","Удалить позицию "+(i+1));
  });
}
function addLine(card,values=[]) {
  const row=node("div","","grid itemLine");
  keys.forEach((key,i)=>{
    const label=node("label","");
    const input=document.createElement("input");
    input.required=true;
    input.name=key;
    input.setAttribute("aria-label",titles[i]);
    if(i===0) {
      input.maxLength=120;
      input.placeholder="Название товара";
    } else {
      input.type="number";
      input.min=i===4?"1":"0";
      input.step=i===4?"1":"0.01";
      input.max=i===4?"1000000":"9999999999.99";
      input.placeholder=i===4?"1":"0,00";
    }
    input.value=values[i]??"";
    label.append(node("span",titles[i]),input);
    row.append(label);
  });
  const remove=button("×","remove",()=>{
    if(row.parentElement.children.length<=1) return;
    row.remove();updateCard(card);clearResult();
  });
  remove.title="Удалить позицию";
  row.append(remove);
  card.querySelector(".products").append(row);
  return row;
}
function readCard(card) {
  return {
    name:card.querySelector(".docTitle").value,
    currency:card.querySelector("select")?.value,
    items:Array.from(card.querySelectorAll(".itemLine"), row=>Array.from(row.querySelectorAll("input"),i=>i.value)),
    open:card.open
  };
}
function nextName() {
  const names=Array.from(rows.querySelectorAll(".docTitle"),i=>i.value.trim());
  let n=1;
  while(names.includes("КП №"+n)) n++;
  return "КП №"+n;
}
function addCard(offer,open=true) {
  const card=node("details","","editor");
  card.open=offer.open??open;
  const summary=node("summary","");
  summary.append(node("b","","caption"),node("span","","counter"),node("span","","excerpt"),node("span","","editLabel"));
  const body=node("div","","editorBody");
  const top=node("div","","editorTop");
  const label=node("label","Название КП","docLabel");
  const title=document.createElement("input");
  title.className="docTitle";title.value=offer.name;title.maxLength=80;title.required=true;
  label.append(title);top.append(label);
  if(mode==="fx") {
    const currency=node("label","Валюта КП","docLabel");
    const select=document.createElement("select");
    for(const code of ["RUB","USD","EUR","CNY","KZT"]) select.add(new Option(code,code));
    select.value=offer.currency||"RUB";
    currency.append(select);top.append(currency);
  }
  top.append(button("Копировать КП","link copyDoc",()=>{
    const copy=addCard({...readCard(card),name:nextName(),open:true});
    copy.querySelector(".docTitle").select();clearResult();
  }));
  top.append(button("Удалить КП","deleteDoc",()=>{
    if(rows.children.length<=2) return;
    card.remove();updateButtons();clearResult();
  }));
  const columns=node("div","","grid columns");
  titles.forEach(t=>columns.append(node("span",t)));
  const add=button("+ Добавить позицию","addLine link",()=>{
    const line=addLine(card);
    updateCard(card);clearResult();line.querySelector("input").focus();
  });
  body.append(top,columns,node("div","","products"),add);
  card.append(summary,body);
  rows.append(card);
  offer.items.forEach(values=>addLine(card,values));
  card.oninput=()=>updateCard(card);
  updateCard(card);updateButtons();
  return card;
}
function loadTab(tab,example=null) {
  if(mode!=="upload") drafts[mode]={offers:Array.from(rows.children,readCard),date:day.value};
  mode=tab;
  clearResult();
  const draft=example?null:drafts[mode];
  const list=draft?.offers??examples[example||mode]??[];
  day.value=draft?.date||"2025-01-15";
  day.required=mode==="fx";
  byId("file").required=mode==="upload";
  byId("file").disabled=mode!=="upload";
  byId("excel").hidden=mode!=="upload";
  byId("inputRows").hidden=mode==="upload";
  byId("add").hidden=mode==="calculate"||mode==="upload";
  byId("options").hidden=mode!=="fx";
  byId("legacy").hidden=mode!=="compare";
  byId("reset").hidden=mode==="upload";
  document.querySelectorAll("nav button").forEach(b=>b.setAttribute("aria-pressed",b.dataset.tab===mode));
  byId("heading").textContent=tabs[mode][0];
  byId("label").textContent=mode==="upload"?"Файл Excel":mode==="calculate"?"Состав предложения":"Коммерческие предложения";
  byId("subtitle").textContent=mode==="fx"?"Одна валюта на КП. Все итоги приводятся к рублям.":"Цены за единицу в рублях без НДС. Ставка в модели — 22%.";
  byId("submit").textContent=tabs[mode][1];
  rows.replaceChildren();
  list.forEach((offer,i)=>addCard(offer,mode!=="compare"||i===0));
  if (mode==="calculate") rows.firstElementChild.open=true;
}
function collect() {
  const used=new Set();
  return Array.from(rows.children,(card,i)=>{
    const doc=readCard(card);
    function fail(field,msg) {
      card.open=true;field.focus();throw Error(msg);
    }
    const name=doc.name.trim();
    if(!name||used.has(name)) fail(card.querySelector(".docTitle"),"Для каждого КП укажи отдельное название. Проверь КП "+(i+1)+".");
    used.add(name);
    const items=doc.items.map((values,index)=>{
      const fields=card.querySelectorAll(".itemLine")[index].querySelectorAll("input");
      const line=Object.fromEntries(keys.map((k,j)=>[k,j?Number(values[j]):values[j].trim()]));
      if(!line.name) fail(fields[0],name+", позиция "+(index+1)+". Укажи название товара.");
      if(line.sale_min>line.sale_max) fail(fields[2],name+", позиция "+(index+1)+" ("+line.name+"). Минимальная цена выше максимальной.");
      return line;
    });
    return mode==="fx"?{name,items,currency:doc.currency}:{name,items};
  });
}
function range(a,b,format=money) {
  return a===b?format(a):format(a)+" – "+format(b);
}
function riskText(row) {
  return row.profit_max<0?"Убыток при любой цене":row.profit_min<0?"Возможен убыток":"Без убытка";
}
function tableFor(doc) {
  const box=node("div","","breakdown");
  const t=node("table","","lineTable");
  const headings=["Товар","Кол-во","Закупка","Выручка","Прибыль","Рентабельность"];
  const header=t.createTHead().insertRow();
  headings.forEach(h=>header.append(node("th",h)));
  const body=t.createTBody();
  function makeRow(parent,item,idx,total=false) {
    const tr=parent.insertRow();
    function col(text,cls="") {
      const cell=tr.insertCell();
      cell.className=cls;
      cell.dataset.label=headings[tr.cells.length-1];
      cell.textContent=text;
      return cell;
    }
    const name=col(total?"Итого по КП":(idx+1)+". "+item.name,"productName");
    if(!total) name.append(node("small",riskText(item),item.profit_min<0?"neg":"safe"));
    col(total?countLabel(doc.items.length):fmt.format(item.quantity));
    col(fmt.format(item.purchase_total));
    function pair(key,formatter) {
      const lo=item[key+"_min"], hi=item[key+"_max"];
      const cell=col("");
      cell.append(node("span",formatter(lo),lo<0?"neg":""),node("span",formatter(hi),hi<0?"neg":""));
    }
    pair("revenue",x=>fmt.format(x));
    pair("profit",x=>fmt.format(x));
    pair("margin",x=>x===null?"—":percent(x));
  }
  doc.items.forEach((item,i)=>makeRow(body,item,i));
  makeRow(t.createTFoot(),doc,0,true);
  box.append(node("p","Суммы в рублях без НДС. Сверху — при минимальной цене, снизу — при максимальной.","tableNote"),t);
  if(doc.items.some(i=>i.margin_min===null||i.margin_max===null)) box.append(node("p","Прочерк означает, что при нулевой выручке рентабельность не определена."));
  const more=node("details","","prices");
  more.append(node("summary","Цены за единицу и НДС 22%"));
  doc.items.forEach((item,i)=>{
    const row=node("div","","priceLine");
    row.append(node("b",(i+1)+". "+item.name),node("span","Закупка "+money(item.purchase_price)),
      node("span","Продажа без НДС "+range(item.sale_min,item.sale_max)),
      node("span","С НДС "+range(item.sale_min_with_vat,item.sale_max_with_vat)));
    more.append(row);
  });
  box.append(more);
  return box;
}
function renderDoc(doc,single,rank=0) {
  const card=node("details","","resultDoc");
  card.open=single;
  const head=node("summary","");
  const title=node("div","","resultTitle");
  title.append(node("b",(single?"":rank+". ")+doc.name+(doc.currency?" · "+doc.currency:"")),
               node("span",countLabel(doc.items.length),"counter"));
  const riskCount=doc.items.filter(x=>x.profit_min<0).length;
  if(riskCount) title.append(node("small","Под риском "+countLabel(riskCount),"neg"));
  head.append(title);
  for(const [label,value] of [
    ["Закупка",money(doc.purchase_total)],
    ["Прибыль мин.",money(doc.profit_min)],
    ["Прибыль макс.",money(doc.profit_max)],
    ["Рентаб. при мин.",percent(doc.margin_min)]
  ]) {
    const metric=node("div","","value");
    metric.append(node("small",label),node("strong",value,value.startsWith("-")?"neg":""));
    head.append(metric);
  }
  head.append(node("span","Состав КП","reveal"));
  card.append(head,tableFor(doc));
  return card;
}
function display(data) {
  out.replaceChildren();
  if(!data.ranking) {
    const bar=node("div","","decision"+(data.profit_min<0?" warn":""));
    bar.append(node("h2","Итоги предложения"),node("strong",riskText(data)));
    out.append(bar,renderDoc(data,true));
  } else {
    if(data.source) showRates(data);
    const chosen=data.recommended_offers;
    const banner=node("div","",chosen.length?"decision":"decision warn");
    const label=node("div","");
    label.append(node("h2",chosen.length?"Рекомендация — "+chosen.join(", "):"Нет безопасного варианта"),node("p",data.reason));
    banner.append(label);
    if(chosen.length){
      const metric=node("div",money(data.ranking[0].profit_min),"metric");
      metric.append(node("small","минимальная прибыль"));banner.append(metric);
    }
    out.append(banner);
    const signature=doc=>JSON.stringify(doc.items.map(x=>[x.name.trim().toLowerCase(),x.quantity]).sort());
    if(new Set(data.ranking.map(signature)).size>1) {
      out.append(node("p","Состав или количество различаются. Рейтинг сравнивает прибыль по целым КП.","warningNote"));
    }
    data.ranking.forEach((doc,i)=>out.append(renderDoc(doc,false,i+1)));
  }
  out.hidden=false;
}
async function submit(scroll=true) {
  if(busy) return;
  clearResult();
  try {
    let path="/api/"+mode, payload;
    if(mode==="upload") {
      path+="?with_items=true";
      payload=new FormData();
      payload.append("file",byId("file").files[0]);
    } else {
      const offers=collect();
      payload=mode==="calculate"?offers[0]:{offers};
      if(mode==="fx") {
        path="/api/compare-currency";
        payload.on_date=day.value;
      }
    }
    lock(true);
    display(await request(path,payload));
    if(scroll && out.getBoundingClientRect().bottom>innerHeight) out.scrollIntoView({block:"start"});
  } catch(e) {showError(e.message);}
  finally {lock(false);statusCheck();}
}
form.onsubmit=e=>{e.preventDefault();submit();};
form.oninput=clearResult;
form.addEventListener("invalid",e=>{
  const card=e.target.closest(".editor");
  if(card) card.open=true;
},true);
byId("add").onclick=()=>{
  const card=addCard({name:nextName(),items:[[]]});
  card.querySelector(".docTitle").select();
  clearResult();
};
byId("reset").onclick=()=>{loadTab(mode,mode);submit(false);};
byId("legacy").onclick=()=>{loadTab("compare","classic");submit(false);};
document.querySelectorAll("nav button").forEach(b=>b.onclick=()=>{
  if (b.dataset.tab!==mode) loadTab(b.dataset.tab);
});
loadTab("compare","compare");
submit(false);
