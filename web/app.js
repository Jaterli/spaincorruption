"use strict";

const $ = (s) => document.querySelector(s);
const NS = "http://www.w3.org/2000/svg";
const MESES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
const num = (v, d = 0) => v == null ? "–" : Number(v).toLocaleString("es-ES", { maximumFractionDigits: d, minimumFractionDigits: d });

const estado = { granularidad: "mes", fuente: "", periodo: null, serie: [], cobertura: [], contraste: [], gobiernos: [], partidos: [], medios: null, todosMedios: false };

async function api(ruta, params = {}) {
  const q = new URLSearchParams(Object.entries(params).filter(([, v]) => v !== "" && v != null));
  const r = await fetch(`/api/${ruta}?${q}`);
  if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
  return r.json();
}

function etiquetaPeriodo(p, larga = false) {
  if (p.length === 4) return p;
  const [a, m] = p.split("-");
  return larga ? `${MESES[+m - 1]} ${a}` : `${MESES[+m - 1]} ${a.slice(2)}`;
}

// Rellena los meses/años sin datos para que el eje temporal no se salte huecos.
function completar(datos, gran, vacio) {
  if (!datos.length) return datos;
  const mapa = new Map(datos.map((d) => [d.periodo, d]));
  const out = [];
  if (gran === "anio") {
    for (let a = +datos[0].periodo; a <= +datos.at(-1).periodo; a++) {
      const p = String(a);
      out.push(mapa.get(p) || { periodo: p, ...vacio });
    }
  } else {
    let [a, m] = datos[0].periodo.split("-").map(Number);
    const [af, mf] = datos.at(-1).periodo.split("-").map(Number);
    while (a < af || (a === af && m <= mf)) {
      const p = `${a}-${String(m).padStart(2, "0")}`;
      out.push(mapa.get(p) || { periodo: p, ...vacio });
      if (++m > 12) { m = 1; a++; }
    }
  }
  return out;
}

function el(tag, attrs = {}, padre) {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (padre) padre.appendChild(e);
  return e;
}

function escalaY(max) {
  // Cuatro tramos "redondos" (1, 2, 2.5, 5 × 10^n) que cubran el máximo
  const objetivo = (max || 1) / 4;
  const p = Math.pow(10, Math.floor(Math.log10(objetivo)));
  const paso = [1, 1.5, 2, 2.5, 3, 4, 5, 6, 7.5, 10].map((f) => f * p).find((v) => v >= objetivo);
  const tope = paso * 4;
  return { tope, ticks: [0, paso, paso * 2, paso * 3, tope] };
}

// ---------- Tooltip ----------
const tip = $("#tooltip");
function mostrarTip(ev, titulo, filas) {
  tip.replaceChildren();
  const t = document.createElement("div");
  t.className = "t"; t.textContent = titulo; tip.appendChild(t);
  for (const [valor, etiqueta, clave] of filas) {
    const f = document.createElement("div"); f.className = "fila";
    if (clave) {
      const c = document.createElement("span"); c.className = "clave";
      if (typeof clave === "string") { c.classList.add("punto-clave"); c.style.background = clave; }
      f.appendChild(c);
    }
    const s = document.createElement("strong"); s.textContent = valor; f.appendChild(s);
    const l = document.createElement("span"); l.textContent = etiqueta; f.appendChild(l);
    tip.appendChild(f);
  }
  tip.hidden = false;
  const r = tip.getBoundingClientRect();
  let x = ev.clientX + 14, y = ev.clientY + 14;
  if (x + r.width > innerWidth - 8) x = ev.clientX - r.width - 14;
  if (y + r.height > innerHeight - 8) y = ev.clientY - r.height - 14;
  tip.style.left = `${x}px`; tip.style.top = `${y}px`;
}
const ocultarTip = () => { tip.hidden = true; };

// ---------- Ejes comunes ----------
function marco(cont, datos, campo, alto, fmtY, maxY) {
  cont.replaceChildren();
  const W = Math.max(cont.clientWidth, 280), H = alto;
  const m = { t: 14, r: 44, b: 26, l: 40 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" }, cont);
  const vals = datos.map((d) => d[campo]).filter((v) => v != null);
  const { tope, ticks } = escalaY(maxY ?? Math.max(...vals, 0));
  const iw = W - m.l - m.r, ih = H - m.t - m.b;
  const y = (v) => m.t + ih - (v / tope) * ih;
  for (const t of ticks) {
    el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), class: t === 0 ? "base" : "grid" }, svg);
    const tx = el("text", { x: m.l - 6, y: y(t) + 4, "text-anchor": "end" }, svg);
    tx.textContent = fmtY(t);
  }
  return { svg, W, H, m, iw, ih, y, tope };
}

function ejeX(f, datos, xCentro) {
  const n = datos.length;
  const mensual = datos[0]?.periodo.length === 7;
  const maxEtiquetas = Math.floor(f.iw / 56);
  let indices;
  if (mensual) {
    const enero = datos.map((d, i) => (d.periodo.endsWith("-01") ? i : -1)).filter((i) => i >= 0);
    const salto = Math.max(1, Math.ceil(enero.length / maxEtiquetas));
    indices = enero.filter((_, k) => k % salto === 0);
    if (!indices.length) indices = [0, n - 1];
  } else {
    const salto = Math.max(1, Math.ceil(n / maxEtiquetas));
    indices = datos.map((_, i) => i).filter((i) => i % salto === 0);
  }
  for (const i of indices) {
    const t = el("text", { x: xCentro(i), y: f.H - 6, "text-anchor": "middle" }, f.svg);
    t.textContent = mensual && datos[i].periodo.endsWith("-01") ? datos[i].periodo.slice(0, 4) : etiquetaPeriodo(datos[i].periodo);
  }
}

// ---------- Gráfico de línea con cruz y tooltip ----------
function sinDatos(cont, texto = "Sin datos todavía") {
  const d = document.createElement("div"); d.className = "sin-datos"; d.textContent = texto;
  cont.replaceChildren(d);
}

function grafLinea(cont, datos, { campo, alto = 260, fmt = (v) => num(v), ref, filasTip, alPulsar, nombre, bandas = [], maxY }) {
  if (!datos.some((d) => d[campo] != null)) { sinDatos(cont); return; }
  const f = marco(cont, datos, campo, alto, fmt, maxY);
  const n = datos.length;
  const x = (i) => f.m.l + (n === 1 ? f.iw / 2 : (i / (n - 1)) * f.iw);
  f.svg.setAttribute("aria-label", `${nombre}: ${n} periodos`);

  // Bandas de fondo (p. ej. Gobiernos): de la mitad del periodo anterior a la del siguiente
  const pos = new Map(datos.map((d, i) => [d.periodo, i]));
  const medio = (i) => Math.min(Math.max(x(i), f.m.l), f.W - f.m.r);
  bandas.forEach((b, k) => {
    const i0 = pos.get(b.desde) ?? (b.desde < datos[0].periodo ? 0 : null);
    const i1 = pos.get(b.hasta) ?? (b.hasta > datos.at(-1).periodo ? n - 1 : null);
    if (i0 == null || i1 == null || i1 < i0) return;
    const x0 = i0 === 0 ? f.m.l : medio(i0 - 0.5), x1 = i1 === n - 1 ? f.W - f.m.r : medio(i1 + 0.5);
    const r = el("rect", { x: x0, y: f.m.t, width: Math.max(0, x1 - x0), height: f.ih, class: `banda ${k % 2 ? "par" : "impar"}` }, f.svg);
    el("title", {}, r).textContent = b.titulo || b.nombre;
    if (x1 - x0 > 70) {
      const t = el("text", { x: x0 + 6, y: f.m.t + 12, class: "banda-texto" }, f.svg);
      t.textContent = b.nombre;
    }
  });

  if (ref != null && ref <= f.tope) {
    el("line", { x1: f.m.l, x2: f.W - f.m.r, y1: f.y(ref), y2: f.y(ref), class: "ref" }, f.svg);
    const t = el("text", { x: f.W - f.m.r + 4, y: f.y(ref) + 14 }, f.svg);
    t.textContent = `media`;
  }

  // Tramos continuos (los null cortan la línea)
  let tramo = [];
  const tramos = [];
  datos.forEach((d, i) => {
    if (d[campo] == null) { if (tramo.length) tramos.push(tramo); tramo = []; }
    else tramo.push([x(i), f.y(d[campo])]);
  });
  if (tramo.length) tramos.push(tramo);
  for (const t of tramos) {
    const dl = t.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)},${p[1].toFixed(1)}`).join("");
    el("path", { d: `${dl}L${t.at(-1)[0]},${f.y(0)}L${t[0][0]},${f.y(0)}Z`, class: "area" }, f.svg);
    el("path", { d: dl, class: "linea" }, f.svg);
    if (t.length === 1) el("circle", { cx: t[0][0], cy: t[0][1], r: 4, class: "punto" }, f.svg);
  }

  // Etiquetas directas selectivas: máximo y último valor
  const validos = datos.map((d, i) => [d[campo], i]).filter(([v]) => v != null);
  const [vmax, imax] = validos.reduce((a, b) => (b[0] > a[0] ? b : a));
  const [vult, iult] = validos.at(-1);
  const marcas = [[imax, vmax, "máx."]];
  if (iult !== imax) marcas.push([iult, vult, ""]);
  for (const [i, v, pre] of marcas) {
    el("circle", { cx: x(i), cy: f.y(v), r: 4, class: "punto" }, f.svg);
    const t = el("text", {
      x: Math.min(Math.max(x(i), f.m.l + 30), f.W - f.m.r - 4), y: f.y(v) - 9,
      "text-anchor": x(i) > f.W - f.m.r - 30 ? "end" : "middle", class: "etiqueta",
    }, f.svg);
    t.textContent = `${pre ? pre + " " : ""}${fmt(v)}`;
  }

  // Capa de interacción: cruz que se ajusta al periodo más cercano
  const cruz = el("line", { y1: f.m.t, y2: f.m.t + f.ih, class: "cruz", visibility: "hidden" }, f.svg);
  const foco = el("circle", { r: 5, class: "punto", visibility: "hidden" }, f.svg);
  const zona = el("rect", { x: f.m.l - 6, y: 0, width: f.iw + 12, height: f.H, class: "zona", tabindex: 0 }, f.svg);
  let actual = n - 1;
  const mostrar = (i, ev) => {
    actual = i;
    const d = datos[i];
    cruz.setAttribute("x1", x(i)); cruz.setAttribute("x2", x(i)); cruz.setAttribute("visibility", "visible");
    if (d[campo] != null) {
      foco.setAttribute("cx", x(i)); foco.setAttribute("cy", f.y(d[campo])); foco.setAttribute("visibility", "visible");
    } else foco.setAttribute("visibility", "hidden");
    const r = zona.getBoundingClientRect();
    const evento = ev || { clientX: r.left + (x(i) / f.W) * r.width, clientY: r.top + 20 };
    mostrarTip(evento, etiquetaPeriodo(d.periodo, true), filasTip(d));
  };
  const indiceDe = (ev) => {
    const r = f.svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * f.W;
    return Math.max(0, Math.min(n - 1, Math.round(((px - f.m.l) / f.iw) * (n - 1))));
  };
  zona.addEventListener("pointermove", (ev) => mostrar(indiceDe(ev), ev));
  zona.addEventListener("pointerleave", () => { cruz.setAttribute("visibility", "hidden"); foco.setAttribute("visibility", "hidden"); ocultarTip(); });
  zona.addEventListener("focus", () => mostrar(actual));
  zona.addEventListener("blur", ocultarTip);
  zona.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowLeft") mostrar(Math.max(0, actual - 1));
    else if (ev.key === "ArrowRight") mostrar(Math.min(n - 1, actual + 1));
    else if (ev.key === "Enter" && alPulsar) alPulsar(datos[actual]);
    else return;
    ev.preventDefault();
  });
  if (alPulsar) zona.addEventListener("click", (ev) => alPulsar(datos[indiceDe(ev)]));
}

// ---------- Gráfico de barras ----------
function grafBarras(cont, datos, { campo, alto = 200, fmt = (v) => num(v), filasTip, alPulsar, nombre }) {
  if (!datos.length) { cont.replaceChildren(); return; }
  const f = marco(cont, datos, campo, alto, fmt);
  const n = datos.length;
  const paso = f.iw / n, hueco = 2, ancho = Math.max(1, paso - hueco);
  const xc = (i) => f.m.l + paso * i + paso / 2;
  f.svg.setAttribute("aria-label", `${nombre}: ${n} periodos`);
  datos.forEach((d, i) => {
    const v = d[campo] || 0;
    const x0 = f.m.l + paso * i + hueco / 2, y0 = f.y(0), y1 = f.y(v);
    if (v > 0) {
      const r = Math.min(4, ancho / 2, y0 - y1);
      el("path", {
        d: `M${x0},${y0}V${y1 + r}Q${x0},${y1} ${x0 + r},${y1}H${x0 + ancho - r}Q${x0 + ancho},${y1} ${x0 + ancho},${y1 + r}V${y0}Z`,
        class: "barra",
      }, f.svg);
    }
    // Zona de pulsación más grande que la barra
    const z = el("rect", { x: f.m.l + paso * i, y: f.m.t, width: paso, height: f.ih, class: "zona", tabindex: n <= 40 ? 0 : -1 }, f.svg);
    const mostrar = (ev) => {
      const r = z.getBoundingClientRect();
      mostrarTip(ev || { clientX: r.right, clientY: r.top + 20 }, etiquetaPeriodo(d.periodo, true), filasTip(d));
    };
    z.addEventListener("pointermove", mostrar);
    z.addEventListener("pointerleave", ocultarTip);
    z.addEventListener("focus", () => mostrar());
    z.addEventListener("blur", ocultarTip);
    if (alPulsar) z.addEventListener("click", () => alPulsar(d));
  });
  ejeX(f, datos, xc);
}

// ---------- Render ----------
function pintarKpis(res, serie) {
  const ult = serie.filter((d) => d.carga > 0).at(-1);
  const curso = estado.parcial;
  const tiles = [
    [num(res.total), "noticias descargadas"],
    [num(res.historias), "casos de corrupción distintos"],
    [ult ? num(ult.indice) : "–", ult ? `índice en ${etiquetaPeriodo(ult.periodo, true)}` : "índice del último periodo"],
    ...(curso ? [[num(curso.historias), `casos en ${etiquetaPeriodo(curso.periodo, true)} (en curso)`]] : []),
    [res.desde ? `${res.desde.slice(0, 4)}–${res.hasta.slice(0, 4)}` : "–", "años cubiertos"],
  ];
  const cont = $("#kpis");
  cont.replaceChildren();
  for (const [v, l] of tiles) {
    const d = document.createElement("div"); d.className = "kpi";
    const a = document.createElement("div"); a.className = "v"; a.textContent = v;
    const b = document.createElement("div"); b.className = "l"; b.textContent = l;
    d.append(a, b); cont.appendChild(d);
  }
}

function tabla(cont, cabeceras, filas) {
  const t = document.createElement("table");
  const thead = t.createTHead().insertRow();
  cabeceras.forEach((c, i) => { const th = document.createElement("th"); th.textContent = c; if (i) th.className = "num"; thead.appendChild(th); });
  const tb = t.createTBody();
  for (const fila of filas) {
    const r = tb.insertRow();
    fila.forEach((v, i) => { const c = r.insertCell(); c.textContent = v; if (i) c.className = "num"; });
  }
  cont.replaceChildren(t);
}

const TABLAS = {
  indice: () => tabla($("#t-indice"),
    ["Periodo", "Índice", "Casos", "Noticias", "Gravedad media", "Condenas (≥8)", "Titulares (GKG)"],
    [...estado.serie].reverse().map((d) => [etiquetaPeriodo(d.periodo, true), num(d.indice, 1), num(d.historias), num(d.noticias), num(d.gravedad, 1), num(d.graves), num(d.titulares)])),
  partidos: () => {
    const { anios, lista } = seriePartidos();
    tabla($("#t-partidos"), ["Año", "Casos", ...lista.map((p) => NOMBRE_PARTIDO[p] || p)],
      [...anios].reverse().map((a) => [a.periodo, num(a.clasificados),
        ...lista.map((p) => `${num(a.partidos[p] || 0)} (${num(100 * (a.partidos[p] || 0) / a.clasificados, 1)} %)`)]));
  },
  medios: () => {
    const { partidos } = estado.medios;
    tabla($("#t-medios"), ["Medio", "Noticias", "PP − PSOE", ...partidos.map((p) => `${p} (dif.)`)],
      mediosVisibles().map((d) => [d.medio, num(d.noticias), `${signo(d.inclinacion)} ± ${num(d.margen, 1)}`,
        ...partidos.map((p) => d.partidos[p] ? `${signo(d.partidos[p].delta)} (${num(d.partidos[p].obs, 1)} %)` : "–")]));
  },
  contraste: () => tabla($("#t-contraste"),
    ["Año", "Índice noticias", "Procesados (CGPJ)", "Condenas (CGPJ)", "Absoluciones (CGPJ)", "IPC (TI)", "Control corrupción (BM)"],
    [...estado.contraste].reverse().map((d) => [d.periodo, num(d.indice, 1), num(d.procesados), num(d.condenas), num(d.absoluciones), num(d.ipc), num(d.wgi, 1)])),
};
const pintarTabla = (clave = "indice") => TABLAS[clave]();

function pintarGraficos() {
  const s = estado.serie;
  const irA = (d) => { estado.periodo = d.periodo; cargarNoticias(); $("#titulo-noticias").scrollIntoView({ behavior: "smooth" }); };
  grafLinea($("#g-indice"), s, {
    campo: "indice", ref: 100, nombre: "Índice", alPulsar: irA,
    bandas: estado.granularidad === "mes" ? estado.gobiernos.map((g) => ({
      desde: g.primer_mes, hasta: g.ultimo_mes, nombre: g.nombre, titulo: `${g.nombre} (${g.partidos})`,
    })) : [],
    filasTip: (d) => [[num(d.indice, 1), "índice", true], [num(d.historias), "casos"], [num(d.graves), "condenas (≥8)"],
      ...(d.titulares ? [[num(d.titulares), "titulares de prensa"]] : [])],
  });
  ejeXLinea($("#g-indice"), s);
  pintarGobiernos();
  grafBarras($("#g-casos"), s, {
    campo: "historias", nombre: "Casos", alPulsar: irA,
    filasTip: (d) => [[num(d.historias), "casos", true], [num(d.noticias), "noticias"]],
  });
  grafLinea($("#g-gravedad"), s.map((d) => ({ ...d, gravedad: d.historias ? d.gravedad : null })), {
    campo: "gravedad", alto: 200, fmt: (v) => num(v, v % 1 ? 1 : 0), nombre: "Gravedad media",
    filasTip: (d) => [[num(d.gravedad, 2), "gravedad media", true]],
  });
  ejeXLinea($("#g-gravedad"), s);

  const c = estado.cobertura;
  $("#panel-cobertura").hidden = !c.length;
  if (c.length) {
    grafLinea($("#g-cobertura"), c, {
      campo: "volumen", nombre: "Cobertura", fmt: (v) => `${num(v, v < 1 ? 2 : 1)} %`,
      filasTip: (d) => [[`${num(d.volumen, 3)} %`, "de los artículos", true], [num(d.tono, 2), "tono medio"]],
    });
    ejeXLinea($("#g-cobertura"), c);
  }
  if (!$("#t-indice").hidden) pintarTabla("indice");
  pintarContraste();
  pintarPartidos();
  pintarMedios();
}

function pintarContraste() {
  const c = estado.contraste;
  $("#panel-contraste").hidden = !c.length;
  if (!c.length) return;
  const graficos = [
    ["#g-c-indice", "indice", "Índice de noticias", (v) => num(v), (d) => [[num(d.indice, 1), "índice", true], [num(d.casos), "casos"]]],
    ["#g-c-procesados", "procesados", "Personas procesadas", (v) => num(v), (d) => [[num(d.procesados), "personas procesadas", true]]],
    ["#g-c-condenas", "condenas", "Sentencias condenatorias", (v) => num(v), (d) => [[num(d.condenas), "condenatorias", true], [num(d.absoluciones), "absolutorias"]]],
    ["#g-c-ipc", "ipc", "Índice de Percepción de la Corrupción", (v) => num(v), (d) => [[num(d.ipc), "de 100", true]]],
    ["#g-c-wgi", "wgi", "Control de la corrupción", (v) => num(v), (d) => [[num(d.wgi, 1), "de 100", true]]],
  ];
  for (const [sel, campo, nombre, fmt, filasTip] of graficos) {
    grafLinea($(sel), c, { campo, alto: 170, nombre, fmt, filasTip, ref: campo === "indice" ? 100 : undefined });
    ejeXLinea($(sel), c);
  }
  if (!$("#t-contraste").hidden) pintarTabla("contraste");
}

// Años a mostrar en el contraste: desde el primero con noticias o datos del CGPJ
// (los índices internacionales empiezan en 1996 y aplastarían el resto)
function recortarContraste(filas) {
  const primero = filas.find((d) => d.indice != null || d.procesados != null);
  if (!primero) return [];
  return completar(filas.filter((d) => d.periodo >= primero.periodo), "anio",
    { indice: null, casos: null, procesados: null, condenas: null, absoluciones: null, ipc: null, wgi: null });
}

// Añade las etiquetas de eje X a un gráfico de línea ya pintado
function ejeXLinea(cont, datos) {
  const svg = cont.querySelector("svg");
  if (!svg || !datos.length) return;
  const [, , W, H] = svg.getAttribute("viewBox").split(" ").map(Number);
  const m = { l: 40, r: 44 }, iw = W - m.l - m.r, n = datos.length;
  ejeX({ svg, W, H, iw }, datos, (i) => m.l + (n === 1 ? iw / 2 : (i / (n - 1)) * iw));
}

function pintarEstado(est) {
  const fecha = est.ultima_actualizacion
    ? new Date(est.ultima_actualizacion).toLocaleString("es-ES", { dateStyle: "long", timeStyle: "short" })
    : null;
  $("#actualizado").textContent = fecha
    ? `Datos actualizados el ${fecha}. Se actualizan automáticamente cada día.`
    : (est.estado === "actualizando" ? "Descargando datos por primera vez…" : "");
  const aviso = $("#aviso-relleno");
  aviso.hidden = est.historico_completo || !est.historico_desde;
  if (!aviso.hidden) {
    const d = new Date(est.historico_desde).toLocaleDateString("es-ES", { month: "long", year: "numeric" });
    aviso.textContent = `Histórico en construcción: ya hay datos desde ${d}. Se irá completando hasta 2017 en los próximos días.`;
  }
}

// ---------- Listado de casos, de 20 en 20 ----------
const POR_PAGINA = 20;
const listado = { desde: 0, total: 0, peticion: 0 };

function filaNoticia(tb, n) {
  const r = tb.insertRow();
  const g = document.createElement("span");
  g.className = "grav" + (n.gravedad >= 8 ? " alta" : ""); g.textContent = num(n.gravedad);
  g.title = n.motivo || "";
  r.insertCell().appendChild(g);
  const f = r.insertCell(); f.className = "fecha"; f.textContent = n.fecha;
  const a = document.createElement("a"); a.href = n.url; a.target = "_blank"; a.rel = "noopener noreferrer";
  // Algunos medios meten el texto del artículo en el título de la página: se recorta
  const largo = n.titulo.length > 200;
  a.textContent = largo ? n.titulo.slice(0, 200).replace(/\s+\S*$/, "") + "…" : n.titulo;
  if (largo) a.title = n.titulo;
  r.insertCell().appendChild(a);
  r.insertCell().textContent = n.fase || "";
  const md = r.insertCell(); md.className = "medio"; md.textContent = n.medio || "";
  if (n.medios > 1) {
    const mas = document.createElement("span");
    mas.className = "mas-medios"; mas.textContent = ` y ${n.medios - 1} más`;
    mas.title = n.lista_medios.join(", ") + (n.medios > n.lista_medios.length ? "…" : "");
    md.appendChild(mas);
  }
}

// seguir = false: filtros nuevos, se empieza de cero; true: «Ver más», se añaden filas
async function cargarNoticias(seguir = false) {
  seguir = seguir === true;  // también se usa como manejador de eventos (recibe el evento)
  const yo = ++listado.peticion;  // si llega una respuesta de una búsqueda anterior, se ignora
  const boton = $("#mas-noticias");
  boton.disabled = true;
  const filas = await api("noticias", {
    periodo: estado.periodo, min_gravedad: $("#min-gravedad").value, q: $("#buscar").value.trim(),
    limite: POR_PAGINA, desde: seguir ? listado.desde : 0,
  });
  if (yo !== listado.peticion) return;
  boton.disabled = false;
  $("#titulo-noticias").textContent = estado.periodo
    ? `Noticias de ${etiquetaPeriodo(estado.periodo, true)}` : "Noticias más graves";
  $("#quitar-periodo").hidden = !estado.periodo;
  const tb = $("#lista-noticias");
  if (!seguir) { tb.replaceChildren(); listado.desde = 0; listado.total = 0; }
  if (!filas.length && !seguir) {
    const c = tb.insertRow().insertCell(); c.colSpan = 5; c.textContent = "No hay noticias con estos filtros.";
  }
  for (const n of filas) filaNoticia(tb, n);
  listado.desde += filas.length;
  // Sin total (p. ej. una API antigua en caché), se sigue ofreciendo más mientras lleguen páginas llenas
  const total = Number(filas[0]?.total);
  if (Number.isFinite(total)) listado.total = total;
  else if (!seguir) listado.total = null;
  const conTotal = Number.isFinite(listado.total) && listado.total > 0;
  const quedan = conTotal ? listado.total - listado.desde : (filas.length === POR_PAGINA ? POR_PAGINA : 0);
  $("#cuenta-noticias").textContent = conTotal ? `${num(listado.desde)} de ${num(listado.total)} casos` : "";
  boton.hidden = quedan <= 0;
  boton.textContent = conTotal ? `Ver ${num(Math.min(POR_PAGINA, quedan))} más` : "Ver más";
}

// Índice medio de cada Gobierno, bajo la gráfica principal
function pintarGobiernos() {
  const cont = $("#gobiernos");
  const filas = estado.gobiernos.filter((g) => g.indice != null);
  cont.hidden = !filas.length;
  cont.replaceChildren();
  if (!filas.length) return;
  const h = document.createElement("h3"); h.textContent = "Índice medio por Gobierno"; cont.appendChild(h);
  const lista = document.createElement("ul");
  for (const g of filas) {
    const li = document.createElement("li");
    const v = document.createElement("strong"); v.className = "gob-indice"; v.textContent = num(g.indice);
    const nombre = document.createElement("span"); nombre.className = "gob-nombre"; nombre.textContent = g.nombre;
    const det = document.createElement("span"); det.className = "gob-det";
    const tramo = `${etiquetaPeriodo(g.primer_mes, true)} – ${etiquetaPeriodo(g.ultimo_mes, true)}`;
    det.textContent = `${g.partidos} · ${tramo}` +
      (g.parcial ? " · en curso" : g.meses < 12 ? ` · solo ${g.meses} meses con datos` : "");
    li.append(v, nombre, det);
    lista.appendChild(li);
  }
  cont.appendChild(lista);
}

// ---------- Colores de partido (variables CSS de styles.css) ----------
const VAR_PARTIDO = { PP: "--pp", PSOE: "--psoe", Vox: "--vox", Podemos: "--podemos", Sumar: "--sumar", Junts: "--junts",
  ERC: "--erc", PNV: "--pnv", Bildu: "--bildu", Cs: "--cs", CC: "--cc", BNG: "--bng", IU: "--iu", "Compromís": "--compromis",
  UPN: "--upn", Otro: "--otro" };
const colorPartido = (p) => `var(${VAR_PARTIDO[p] || "--otro"})`;
function marcaPartido(p) {
  const m = document.createElement("span"); m.className = "marca-partido"; m.style.background = colorPartido(p);
  return m;
}
// Un gráfico de línea con el color de un partido: basta con redefinir la serie en su contenedor
function teñir(cont, p) {
  const c = colorPartido(p);
  cont.style.setProperty("--series-1", c);
  cont.style.setProperty("--series-1-soft", `color-mix(in srgb, ${c} 16%, transparent)`);
}

// ---------- Partidos implicados: un gráfico pequeño por partido, todos con la misma escala ----------
const NOMBRE_PARTIDO = { Otro: "Otros partidos" };
function seriePartidos() {
  // Años cerrados; el % se calcula sobre los casos ya clasificados (todos, al terminar el relleno)
  const anios = estado.partidos.filter((a) => !a.parcial && a.clasificados > 0);
  const totales = {};
  for (const a of anios) for (const [p, n] of Object.entries(a.partidos)) totales[p] = (totales[p] || 0) + n;
  const lista = Object.keys(totales).filter((p) => totales[p] >= 20).sort((a, b) => totales[b] - totales[a]);
  return { anios, lista };
}

function pintarPartidos() {
  const { anios, lista } = seriePartidos();
  const panel = $("#panel-partidos");
  panel.hidden = !lista.length;
  if (!lista.length) return;
  const casos = anios.reduce((s, a) => s + a.casos, 0), hechos = anios.reduce((s, a) => s + a.clasificados, 0);
  const aviso = $("#aviso-partidos");
  aviso.hidden = hechos >= casos;
  aviso.textContent = `Clasificación en curso: ${num(100 * hechos / casos)} % de los casos revisados. Las cifras pueden cambiar.`;
  const datos = (p) => anios.map((a) => ({ periodo: a.periodo, pct: 100 * (a.partidos[p] || 0) / a.clasificados, n: a.partidos[p] || 0, total: a.clasificados }));
  const maxY = Math.max(...lista.flatMap((p) => datos(p).map((d) => d.pct)));
  const cont = $("#g-partidos");
  cont.replaceChildren();
  // Primero todas las casillas y después los gráficos: así cada uno mide el ancho de la
  // cuadrícula ya colocada (dibujando uno a uno, los primeros medían un ancho provisional)
  const graficos = lista.map((p) => {
    const caja = document.createElement("div");
    const h = document.createElement("h3"); h.append(marcaPartido(p), NOMBRE_PARTIDO[p] || p);
    const g = document.createElement("div"); g.className = "grafico";
    teñir(g, p);
    caja.append(h, g); cont.appendChild(caja);
    return [p, g];
  });
  for (const [p, g] of graficos) {
    const d = datos(p);
    grafLinea(g, d, {
      campo: "pct", alto: 150, maxY, nombre: `Casos con ${p} implicado`, fmt: (v) => `${num(v)} %`,
      filasTip: (x) => [[`${num(x.pct, 1)} %`, "de los casos", colorPartido(p)], [num(x.n), `casos de ${num(x.total)}`]],
    });
    ejeXLinea(g, d);
  }
  if (!$("#t-partidos").hidden) pintarTabla("partidos");
}

// ---------- Enfoque de cada medio: puntos con margen de error sobre un eje PSOE ← 0 → PP ----------
const MEDIOS_INICIALES = 25;
const signo = (v, d = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + num(Math.abs(v), d);

function mediosVisibles() {
  const m = estado.medios?.medios || [];
  // Los más grandes (ya vienen ordenados por noticias), y después por inclinación
  const sel = estado.todosMedios ? m : m.slice(0, MEDIOS_INICIALES);
  return [...sel].sort((a, b) => b.inclinacion - a.inclinacion);
}

function pintarMedios() {
  const datos = estado.medios;
  const panel = $("#panel-medios");
  panel.hidden = !datos?.medios.length;
  if (panel.hidden) return;
  $("#minimo-medios").textContent = num(datos.minimo);
  const boton = $("#todos-medios");
  boton.hidden = datos.medios.length <= MEDIOS_INICIALES;
  boton.textContent = estado.todosMedios ? `Ver solo los ${MEDIOS_INICIALES} con más noticias` : `Ver los ${datos.medios.length} medios`;

  const filas = mediosVisibles();
  const cont = $("#g-medios");
  cont.replaceChildren();
  const fila = 22, m = { t: 34, r: 56, b: 10, l: Math.min(190, Math.max(120, cont.clientWidth * 0.26)) };
  const W = Math.max(cont.clientWidth, 320), H = m.t + filas.length * fila + m.b;
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": `Enfoque de ${filas.length} medios entre PSOE y PP` }, cont);
  const ext = Math.max(10, Math.ceil(Math.max(...filas.map((d) => Math.abs(d.inclinacion) + d.margen)) / 10) * 10);
  const iw = W - m.l - m.r;
  const x = (v) => m.l + ((v + ext) / (2 * ext)) * iw;
  // Rejilla y eje
  for (let v = -ext; v <= ext; v += ext / 2) {
    el("line", { x1: x(v), x2: x(v), y1: m.t - 6, y2: H - m.b, class: v === 0 ? "base" : "grid" }, svg);
    const t = el("text", { x: x(v), y: m.t - 10, "text-anchor": "middle" }, svg);
    t.textContent = v === 0 ? "0" : signo(v, 0);
  }
  const izq = el("text", { x: m.l, y: 12, "text-anchor": "start", class: "etiqueta lado-psoe" }, svg); izq.textContent = "← más sobre el PSOE";
  const der = el("text", { x: W - m.r, y: 12, "text-anchor": "end", class: "etiqueta lado-pp" }, svg); der.textContent = "más sobre el PP →";
  const partido = (d, p) => d.partidos[p] ? `${num(d.partidos[p].obs, 1)} % (esperado ${num(d.partidos[p].esp, 1)} %)` : "–";
  filas.forEach((d, i) => {
    const y = m.t + i * fila + fila / 2;
    const nombre = el("text", { x: m.l - 10, y: y + 4, "text-anchor": "end", class: "medio-nombre" }, svg);
    nombre.textContent = d.medio;
    const claro = Math.abs(d.inclinacion) > d.margen;
    el("line", { x1: x(Math.max(-ext, d.inclinacion - d.margen)), x2: x(Math.min(ext, d.inclinacion + d.margen)), y1: y, y2: y, class: "margen" }, svg);
    // Color del partido hacia el que se inclina, solo si la diferencia supera el margen de error
    const lado = d.inclinacion > 0 ? "pp" : "psoe";
    el("circle", { cx: x(d.inclinacion), cy: y, r: 4.5, class: claro ? `punto ${lado}` : "punto hueco" }, svg);
    const v = el("text", { x: W - m.r + 8, y: y + 4, "text-anchor": "start", class: claro ? `lado-${lado}` : "" }, svg);
    v.textContent = signo(d.inclinacion);
    const z = el("rect", { x: 0, y: y - fila / 2, width: W, height: fila, class: "zona", tabindex: 0 }, svg);
    const tip = (ev) => {
      const r = z.getBoundingClientRect();
      mostrarTip(ev || { clientX: r.left + x(d.inclinacion) / W * r.width, clientY: r.top }, d.medio, [
        [`${signo(d.inclinacion)} ± ${num(d.margen, 1)}`, "puntos (PP − PSOE)"],
        [partido(d, "PP"), "implican al PP", colorPartido("PP")],
        [partido(d, "PSOE"), "implican al PSOE", colorPartido("PSOE")],
        [num(d.noticias), "noticias de corrupción"],
      ]);
    };
    z.addEventListener("pointermove", tip);
    z.addEventListener("pointerleave", ocultarTip);
    z.addEventListener("focus", () => tip());
    z.addEventListener("blur", ocultarTip);
  });
  if (!$("#t-medios").hidden) pintarTabla("medios");
}

async function cargar() {
  const vacioSerie = { historias: 0, noticias: 0, carga: 0, gravedad: null, graves: 0, indice: 0 };
  const [res, serie, cob, est, contr, gob, part, med] = await Promise.all([
    api("resumen"),
    api("serie", { granularidad: estado.granularidad, fuente: estado.fuente }),
    api("cobertura", { granularidad: estado.granularidad }),
    api("estado"),
    api("contraste", { fuente: estado.fuente }),
    api("gobiernos", { fuente: estado.fuente }),
    api("partidos", { fuente: estado.fuente }),
    api("medios").catch(() => null),
  ]);
  estado.medios = med;
  estado.gobiernos = gob;
  estado.partidos = part;
  estado.contraste = recortarContraste(contr);
  pintarEstado(est);
  // El periodo en curso no se dibuja: un mes a medias parecería una caída
  estado.parcial = serie.find((d) => d.parcial) || null;
  estado.serie = completar(serie.filter((d) => !d.parcial), estado.granularidad, vacioSerie);
  estado.cobertura = completar(cob, estado.granularidad, { volumen: null, tono: null });
  const hayDatos = estado.serie.length > 0;
  $("#vacio").hidden = hayDatos || res.total > 0;
  for (const id of ["#panel-indice", "#panel-casos"]) $(id).hidden = !hayDatos;
  pintarKpis(res, estado.serie);
  if (hayDatos || estado.cobertura.length) pintarGraficos();
  else pintarContraste();
  cargarNoticias();
}

$("#granularidad").addEventListener("change", (e) => { estado.granularidad = e.target.value; estado.periodo = null; cargar(); });
$("#fuente").addEventListener("change", (e) => { estado.fuente = e.target.value; cargar(); });
$("#min-gravedad").addEventListener("change", cargarNoticias);
let espera;
$("#buscar").addEventListener("input", () => { clearTimeout(espera); espera = setTimeout(cargarNoticias, 300); });
$("#quitar-periodo").addEventListener("click", () => { estado.periodo = null; cargarNoticias(); });
$("#mas-noticias").addEventListener("click", () => cargarNoticias(true));
$("#todos-medios").addEventListener("click", () => { estado.todosMedios = !estado.todosMedios; pintarMedios(); });
for (const boton of document.querySelectorAll("[data-tabla]")) {
  boton.addEventListener("click", (e) => {
    const clave = e.target.dataset.tabla;
    const t = $(`#t-${clave}`); t.hidden = !t.hidden;
    e.target.textContent = t.hidden ? "Ver tabla" : "Ocultar tabla";
    if (!t.hidden) pintarTabla(clave);
  });
}
let rs;
addEventListener("resize", () => {
  clearTimeout(rs);
  rs = setTimeout(() => (estado.serie.length || estado.cobertura.length ? pintarGraficos() : pintarContraste()), 150);
});

cargar().catch((e) => {
  $("#vacio").hidden = false;
  console.error(e);
});
