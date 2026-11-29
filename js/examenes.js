/* SabIA - Evaluaciones por asignatura, guía y niveles con desbloqueo progresivo.
   Se carga DESPUES de app.js y reemplaza la antigua pestaña de evaluación. */
'use strict';

const EX_NIVELES = [
  { k: 'facil', nombre: 'Fácil', icono: '🟢', color: '#22C55E' },
  { k: 'medio', nombre: 'Medio', icono: '🟡', color: '#F59E0B' },
  { k: 'dificil', nombre: 'Difícil', icono: '🔴', color: '#EF4444' }
];
let EXI = null;
let exRun = null;
let exPrecargado = false;
let exGuia = null;

const exH = h => String(h || '').replace(/src="content\//g, 'src="' + BASE + 'content/');
const exNota = n => Number(n).toFixed(1).replace('.', ',');
const exClave = (id, k) => asigClave() + 'g' + perfil.grado + ':' + id + ':' + k;
const exProg = () => JSON.parse(localStorage.getItem('ex_prog') || '{}');
const notaMin = () => (EXI && EXI.notaMinima) || 3;
function exMejor(id, k) { const p = exProg()[exClave(id, k)]; return p ? p.mejor : null; }

/* La app llama a cargarQuiz(); ahora carga las evaluaciones nuevas */
function cargarQuiz() { return cargarExamenes(); }

async function cargarExamenes() {
  const a = $('quizArea');
  if (!perfil.grado) { a.innerHTML = vacio('🎓', 'Elige tu grado para ver tus evaluaciones'); return; }
  const kIdx = 'examenes_indice' + (asigEsBase() ? '' : ':' + asigActual().id);
  let data = null;
  try {
    const r = await fetch(url(asigPrefijo() + 'examenes/indice.json'), { cache: 'no-cache' });
    if (r.ok) { data = await r.json(); await idbSet(kIdx, data); }
  } catch (e) {}
  if (!data) data = await idbGet(kIdx);
  EXI = data && data.grados ? data.grados[String(perfil.grado)] : null;
  if (!EXI || !EXI.evaluaciones || !EXI.evaluaciones.length) {
    a.innerHTML = vacio('📝', 'Aún no hay evaluaciones de ' + esc(asigActual().nombre) + ' para este grado. ¡Pronto!'); return;
  }
  exGuia = null;
  exPrecargado = false;
  pintarListaEx();
  precargarExamenes();
}

function resumenEx(evs) {
  let sup = 0, disp = 0;
  evs.forEach(ev => EX_NIVELES.forEach(n => {
    const nv = ev.niveles[n.k];
    if (nv && nv.disponible) {
      disp++;
      const m = exMejor(ev.id, n.k);
      if (m !== null && m >= notaMin()) sup++;
    }
  }));
  return { sup: sup, disp: disp };
}

function pintarGuiasEx() {
  exGuia = null;
  $('quizArea').innerHTML = '<p class="ex-sub">Elige una guía para ver sus evaluaciones 📚</p>' +
    EXI.guias.map((g, i) => {
      const r = resumenEx(EXI.evaluaciones.filter(ev => ev.guia === g.n));
      return '<button class="ex-card" style="--c:' + COLORES[i % COLORES.length] + '" onclick="abrirGuiaEx(' + g.n + ')">' +
        '<b>' + (g.icono ? esc(g.icono) + ' ' : '') + esc(g.titulo) + '</b>' +
        '<small>' + (r.disp ? '🏅 ' + r.sup + ' de ' + r.disp + ' niveles superados' : '🚧 Próximamente') + '</small></button>';
    }).join('');
}

function abrirGuiaEx(n) {
  const r = resumenEx(EXI.evaluaciones.filter(ev => ev.guia === n));
  if (!r.disp) return toast('🚧 Esta guía llega pronto');
  exGuia = n;
  pintarListaEx();
}

function pintarListaEx() {
  const conGuias = EXI.guias && EXI.guias.length;
  if (conGuias && exGuia === null) return pintarGuiasEx();
  let cab = '';
  if (conGuias) {
    const g = EXI.guias.find(x => x.n === exGuia);
    cab = '<button class="mini gris ex-atras" onclick="pintarGuiasEx()">← Guías</button>' +
      '<div class="ex-cab"><h3>' + esc(g ? g.titulo : '') + '</h3></div>';
  }
  $('quizArea').innerHTML = cab + '<p class="ex-sub">Elige una evaluación y supera sus tres niveles 💪</p>' +
    EXI.evaluaciones.map((ev, i) => ({ ev: ev, i: i }))
      .filter(o => !conGuias || o.ev.guia === exGuia)
      .map(o => {
        const ev = o.ev, i = o.i;
        const sup = EX_NIVELES.filter(n => { const m = exMejor(ev.id, n.k); return m !== null && m >= notaMin(); }).length;
        const disp = EX_NIVELES.filter(n => ev.niveles[n.k] && ev.niveles[n.k].disponible).length;
        return '<button class="ex-card" style="--c:' + COLORES[i % COLORES.length] + '" onclick="verNiveles(' + i + ')">' +
          '<span class="ex-cod">' + esc(ev.codigo) + '</span><b>' + esc(ev.titulo) + '</b>' +
          (ev.lema ? '<em>“' + esc(ev.lema) + '”</em>' : '') +
          '<small>' + (disp ? '🏅 ' + sup + ' de 3 niveles superados' : '🚧 Próximamente') + '</small></button>';
      }).join('');
}

function nivelAbierto(ev, j) {
  if (EXI.desbloqueo === false || j === 0) return true;
  const prev = ev.niveles[EX_NIVELES[j - 1].k];
  if (!prev || !prev.disponible) return true;
  const m = exMejor(ev.id, EX_NIVELES[j - 1].k);
  return m !== null && m >= notaMin();
}

function verNiveles(i) {
  const ev = EXI.evaluaciones[i], min = notaMin();
  $('quizArea').innerHTML =
    '<button class="mini gris ex-atras" onclick="pintarListaEx()">← Evaluaciones</button>' +
    '<div class="ex-cab"><span class="ex-cod">' + esc(ev.codigo) + '</span><h3>' + esc(ev.titulo) + '</h3>' +
    (ev.lema ? '<em>“' + esc(ev.lema) + '”</em>' : '') + '</div>' +
    EX_NIVELES.map((n, j) => {
      const nv = ev.niveles[n.k] || {};
      const mejor = exMejor(ev.id, n.k);
      let estado, cls = '';
      if (!nv.disponible) { estado = '🚧 Próximamente'; cls = 'off'; }
      else if (!nivelAbierto(ev, j)) { estado = '🔒 Supera el nivel anterior con ' + exNota(min) + ' o más'; cls = 'lock'; }
      else estado = nv.preguntas + ' preguntas · ' + nv.minutos + ' min' +
        (mejor !== null ? ' · Mejor nota: ' + exNota(mejor) + (mejor >= min ? ' ✅' : '') : '');
      return '<button class="ex-nivel ' + cls + '" style="--c:' + n.color + '" onclick="empezarNivel(' + i + ',' + j + ')">' +
        '<i>' + n.icono + '</i><div><small>' + n.nombre + '</small><b>' + esc(nv.titulo || n.nombre) + '</b><span>' + estado + '</span></div></button>';
    }).join('');
}

async function empezarNivel(i, j) {
  const ev = EXI.evaluaciones[i], n = EX_NIVELES[j], nv = ev.niveles[n.k] || {};
  if (!nv.disponible) return toast('🚧 Este nivel llega pronto');
  if (!nivelAbierto(ev, j)) return toast('🔒 Supera el nivel anterior con ' + exNota(notaMin()) + ' o más');
  toast('Cargando examen…');
  let ex = null;
  try {
    const r = await fetch(url(nv.archivo), { cache: 'no-cache' });
    if (r.ok) { ex = await r.json(); await idbSet('examen:' + nv.archivo, ex); }
  } catch (e) {}
  if (!ex) ex = await idbGet('examen:' + nv.archivo);
  if (!ex || !ex.preguntas || !ex.preguntas.length) return toast('Este examen aún no está descargado y no hay internet');
  exRun = { i: i, j: j, ev: ev, n: n, nv: nv, ex: ex, preguntas: [], idx: 0, puntaje: 0, resp: [],
            inicio: 0, fin: 0, timer: null, acabado: false };
  pintarIntroEx();
}

function pintarIntroEx() {
  const r = exRun;
  $('exTitulo').textContent = r.ev.codigo + ' · ' + r.n.nombre;
  $('exReloj').style.display = 'none';
  $('exCuerpo').innerHTML =
    '<div class="ex-intro"><div class="ex-emoji">' + r.n.icono + '</div>' +
    '<h2>' + esc(r.nv.titulo) + '</h2><p class="ex-lema">' + esc(r.ev.titulo) + '</p>' +
    '<ul class="ex-datos"><li>📝 ' + r.ex.preguntas.length + ' preguntas</li>' +
    '<li>⏱️ ' + r.ex.minutos + ' minutos, contados desde que pulses Comenzar</li>' +
    '<li>💡 Después de cada respuesta verás la explicación</li>' +
    '<li>🎯 Con ' + exNota(notaMin()) + ' o más desbloqueas el siguiente nivel</li></ul>' +
    '<input type="text" id="exNombre" placeholder="Tu nombre completo *" maxlength="80" value="' + esc(perfil.nombre || '') + '">' +
    '<button class="btn grande" onclick="iniciarExamen()">Comenzar 🚀</button></div>';
  $('examen').classList.add('abierto');
  $('exCuerpo').scrollTop = 0;
}

function exBarajar(lista) {
  const bloques = [];
  lista.forEach(q => {
    const ult = bloques[bloques.length - 1];
    if (q.contexto && ult && ult[0].contexto === q.contexto) ult.push(q); else bloques.push([q]);
  });
  for (let i = bloques.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [bloques[i], bloques[j]] = [bloques[j], bloques[i]];
  }
  return [].concat.apply([], bloques);
}

function iniciarExamen() {
  const nom = $('exNombre').value.trim();
  if (nom.length < 3) { $('exNombre').style.borderColor = '#FF3D81'; return toast('Escribe tu nombre completo'); }
  perfil.nombre = nom; guardarPerfil();
  const r = exRun;
  r.preguntas = exBarajar(r.ex.preguntas);
  r.idx = 0; r.puntaje = 0; r.resp = [];
  r.inicio = Date.now(); r.fin = r.inicio + r.ex.minutos * 60000;
  $('exReloj').style.display = '';
  r.timer = setInterval(exTick, 1000);
  exTick();
  pintarPreguntaEx();
}

function exTick() {
  const r = exRun; if (!r || r.acabado) return;
  const seg = Math.max(0, Math.ceil((r.fin - Date.now()) / 1000));
  const m = Math.floor(seg / 60), s = seg % 60, el = $('exReloj');
  el.textContent = '⏳ ' + m + ':' + (s < 10 ? '0' : '') + s;
  el.classList.toggle('alerta', seg <= 300);
  if (seg <= 0) { toast('⏰ ¡Se acabó el tiempo!'); terminarExamen(true); }
}

function pintarPreguntaEx() {
  const r = exRun, q = r.preguntas[r.idx], prev = r.idx > 0 ? r.preguntas[r.idx - 1] : null, L = ['A', 'B', 'C', 'D'];
  let ctx = '';
  if (q.contexto) ctx = '<div class="ex-ctx"><span class="ex-ctx-t">' +
    (prev && prev.contexto === q.contexto ? '[Continuando con el contexto anterior]' : '[Lee la siguiente información]') +
    '</span><br>' + exH(q.contexto) + '</div>';
  $('exCuerpo').innerHTML =
    '<div class="ex-barra"><div style="width:' + (r.idx / r.preguntas.length * 100) + '%"></div></div>' +
    '<small class="ex-cuenta">Pregunta ' + (r.idx + 1) + ' de ' + r.preguntas.length + '</small>' + ctx +
    '<div class="ex-preg">' + exH(q.texto) + '</div>' +
    '<div class="ex-ops">' + q.opciones.map((o, k) =>
      '<button class="ex-op" onclick="responderEx(' + k + ')"><b>' + L[k] + ')</b> <span>' + exH(o) + '</span></button>').join('') + '</div>' +
    '<div id="exFb" class="ex-fb" style="display:none"></div>' +
    '<button id="exSig" class="btn grande" style="display:none" onclick="siguienteEx()">Siguiente ➡️</button>';
  $('exCuerpo').scrollTop = 0;
}

function responderEx(k) {
  const r = exRun; if (!r || r.acabado || r.resp[r.idx]) return;
  const q = r.preguntas[r.idx], bs = document.querySelectorAll('#exCuerpo .ex-op');
  bs.forEach(b => b.disabled = true);
  const ok = k === q.correcta;
  r.resp[r.idx] = { n: q.n, e: 'ABCD'[k], c: 'ABCD'[q.correcta] };
  if (ok) r.puntaje++;
  bs[k].classList.add(ok ? 'ok' : 'mal');
  if (!ok) bs[q.correcta].classList.add('ok');
  const fb = $('exFb');
  fb.className = 'ex-fb ' + (ok ? 'ok' : 'mal'); fb.style.display = 'block';
  const expMal = (q.retroOpc && q.retroOpc[k]) || q.retroMal;
  fb.innerHTML = ok
    ? '¡Correcto! ✔️<br><br>' + exH(q.retroOk)
    : 'Incorrecto ❌<br><br>' + exH(expMal) + '<br><br><b>✅ La correcta era ' + 'ABCD'[q.correcta] + ':</b> ' + exH(q.retroOk);
  const sig = $('exSig'); sig.style.display = 'block';
  sig.textContent = r.idx + 1 < r.preguntas.length ? 'Siguiente ➡️' : 'Ver mi resultado 🏆';
  sig.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function siguienteEx() {
  const r = exRun; if (!r) return;
  r.idx++;
  if (r.idx < r.preguntas.length) pintarPreguntaEx(); else terminarExamen(false);
}

async function terminarExamen(porTiempo) {
  const r = exRun; if (!r || r.acabado) return;
  r.acabado = true; clearInterval(r.timer); $('exReloj').style.display = 'none';
  const total = r.preguntas.length;
  const resp = r.preguntas.map((q, i) => r.resp[i] || { n: q.n, e: '-', c: 'ABCD'[q.correcta] });
  const nota = Number((r.puntaje / total * 5).toFixed(1));
  const seg = Math.min(Math.round((Date.now() - r.inicio) / 1000), r.ex.minutos * 60);
  const key = exClave(r.ev.id, r.n.k), prog = exProg(), min = notaMin();
  const antes = prog[key] ? prog[key].mejor : 0;
  const p = prog[key] || { mejor: 0, intentos: 0 };
  p.mejor = Math.max(p.mejor, nota); p.intentos++; p.ultima = nota; prog[key] = p;
  localStorage.setItem('ex_prog', JSON.stringify(prog));
  const supero = nota >= min, sig = EX_NIVELES[r.j + 1], sigNv = sig ? r.ev.niveles[sig.k] : null;
  let extra = '', irSig = false;
  if (supero && antes < min) {
    if (sigNv && sigNv.disponible && EXI.desbloqueo !== false) { extra = '🔓 ¡Desbloqueaste el nivel ' + sig.nombre + '!'; irSig = true; }
    else if (!sig) extra = '🏅 ¡Superaste los tres niveles de esta evaluación!';
  } else if (supero && sigNv && sigNv.disponible) irSig = true;
  sumarXP(r.puntaje * 10, 'Evaluación terminada');
  const msg = supero ? '¡Muy bien! Lo lograste 🎉' : 'Casi lo logras. Repasa la guía y vuelve a intentarlo 💪';
  $('exCuerpo').innerHTML =
    '<div class="ex-intro"><div class="ex-emoji">' + (supero ? '🏆' : '📚') + '</div>' +
    '<h2>' + (porTiempo ? '¡Se acabó el tiempo!' : '¡Prueba finalizada!') + '</h2>' +
    '<div class="ex-nota">' + exNota(nota) + ' <small>/ 5,0</small></div>' +
    '<p class="ex-lema">' + r.puntaje + ' de ' + total + ' respuestas correctas</p>' +
    '<p>' + msg + '</p>' + (extra ? '<p class="ex-extra">' + extra + '</p>' : '') +
    '<p id="exGuardado" class="ex-guardado">Guardando resultado… ⏳</p>' +
    (irSig ? '<button class="btn grande" onclick="irSiguienteEx()">Ir al nivel ' + sig.nombre + ' ➡️</button>' : '') +
    '<button class="btn grande alt" onclick="reintentarEx()">🔄 Intentar de nuevo</button>' +
    '<button class="btn grande gris" onclick="salirExamen()">Volver a los niveles</button></div>';
  $('exCuerpo').scrollTop = 0;
  const datos = { nombre: perfil.nombre, grado: perfil.grado, asignatura: asigActual().nombre, codigo: r.ev.codigo,
                  titulo: asigActual().nombre + ' · ' + r.ev.titulo,
                  nivel: r.n.nombre, puntaje: r.puntaje, total: total, nota: nota, segundos: seg,
                  tiempoAgotado: !!porTiempo, respuestas: resp };
  const est = await enviarResultadoEx(datos);
  const g = $('exGuardado');
  if (g) g.textContent = est === 'ok' ? '✅ Resultado guardado' :
    est === 'cola' ? '📥 Sin conexión: se enviará cuando vuelva el internet' : '⚠️ No se pudo guardar. Se reintentará más tarde.';
}

async function enviarResultadoEx(d) {
  if (!navigator.onLine) { cola('cola_examenes', d); return 'cola'; }
  try {
    const r = await api('examen', d);
    if (r && r.exito !== false && !r.error) return 'ok';
    cola('cola_examenes', d); return 'error';
  } catch (e) { cola('cola_examenes', d); return 'cola'; }
}

async function vaciarColaExamenes() {
  if (!navigator.onLine) return;
  const pend = cola('cola_examenes'); if (!pend.length) return;
  localStorage.setItem('cola_examenes', '[]');
  for (const d of pend) await enviarResultadoEx(d);
}

function cerrarExamenUI() { $('examen').classList.remove('abierto'); }
function salirExamen() {
  const r = exRun;
  if (r && r.timer && !r.acabado) {
    if (!confirm('¿Salir del examen? Perderás este intento.')) return;
    clearInterval(r.timer);
  }
  cerrarExamenUI();
  const i = r ? r.i : null; exRun = null;
  if (i !== null && EXI) verNiveles(i);
}
function reintentarEx() { const r = exRun; if (!r) return; cerrarExamenUI(); exRun = null; empezarNivel(r.i, r.j); }
function irSiguienteEx() { const r = exRun; if (!r) return; cerrarExamenUI(); exRun = null; empezarNivel(r.i, r.j + 1); }

async function precargarExamenes() {
  if (exPrecargado || !navigator.onLine || !EXI) return;
  exPrecargado = true;
  for (const ev of EXI.evaluaciones) for (const n of EX_NIVELES) {
    const nv = ev.niveles[n.k]; if (!nv || !nv.disponible) continue;
    try {
      const r = await fetch(url(nv.archivo)); if (!r.ok) continue;
      const ex = await r.json(); await idbSet('examen:' + nv.archivo, ex);
      const blob = ex.preguntas.map(q => [q.contexto, q.texto, q.retroOk, q.retroMal].concat(q.opciones).join(' ')).join(' ');
      const re = /src="([^"]+)"/g; let m;
      while ((m = re.exec(blob))) { try { await fetch(url(m[1])); } catch (e) {} }
    } catch (e) {}
  }
}

window.addEventListener('online', vaciarColaExamenes);
window.addEventListener('load', () => setTimeout(vaciarColaExamenes, 1500));
