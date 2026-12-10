#!/usr/bin/env python3
"""Convierte los examenes en Word a JSON para SabIA.

Matematicas (como siempre):
  entrada: examenes_fuente/gNN/S#-E#_Nivel.docx  + examenes_fuente/gNN/indice.json
  salida : content/examenes/...
Otras asignaturas (geometria, estadistica, fisica...):
  entrada: asignaturas/<asignatura>/examenes_fuente/gNN/...
  salida : content/<asignatura>/examenes/...
La lista de asignaturas se lee de content/asignaturas.json.
Los examenes con errores NO se publican y se avisan como error en la pestana Actions.
"""
import hashlib, html, json, re, shutil, time, unicodedata
from pathlib import Path
from docx import Document
from docx.oxml.ns import qn
from docx.table import Table

NIVELES = ['facil', 'medio', 'dificil']
NOMBRE_NIVEL = {'facil': 'Fácil', 'medio': 'Medio', 'dificil': 'Difícil'}
A_BLIP = '{http://schemas.openxmlformats.org/drawingml/2006/main}blip'
R_EMBED = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed'
R_ID = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id'
V_IMAGEDATA = '{urn:schemas-microsoft-com:vml}imagedata'
M_OMATH = '{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath'

RE_MIN = re.compile(r'^\s*Minutos\s*:\s*(\d+)', re.I)
RE_OMITIR = re.compile(r'^\s*(T[ií]tulo|Inicio|Fin)\s*:', re.I)
RE_CTX = re.compile(r'^\s*Contexto\s*:\s*', re.I)
RE_SIT = re.compile(r'^\s*Situaci[oó]n\s+para\s+la[s]?\s+preguntas?\s+([^:]{1,40}?)\s*:\s*', re.I)
RE_MISMO = re.compile(r'^\s*Mismo\s+contexto\b', re.I)
RE_PREG = re.compile(r'^\s*Pregunta\s*(\d+)\s*[:.]\s*', re.I)
RE_OPC = re.compile(r'^\s*([A-Da-d])\s*[\)\.\-]\s*')
RE_RESP = re.compile(r'^\s*Respuesta\s+correcta\s*:\s*([A-Da-d])', re.I)
RE_JC = re.compile(r'^\s*Justificaci[oó]n\s+correcta\s*:\s*', re.I)
RE_JI = re.compile(r'^\s*Justificaci[oó]n\s+incorrecta\s*:\s*', re.I)

AVISOS = []
SUP_UNI = str.maketrans('⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ', '0123456789+-n')
RE_SUP_UNI = re.compile('[⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻ⁿ]+')
RE_CARET = re.compile(r'\^(?:\(([^()]*)\)|\{([^{}]*)\}|([-+]?(?:\d+|[A-Za-z])))')


def exp_html(t):
    t = RE_CARET.sub(lambda m: '<sup>%s</sup>' % (m.group(1) or m.group(2) or m.group(3)), t)
    return RE_SUP_UNI.sub(lambda m: '<sup>%s</sup>' % m.group(0).translate(SUP_UNI), t)


def unir(segs):
    out = []
    for s in segs:
        if out and 't' in s and 't' in out[-1] and all(s[k] == out[-1][k] for k in ('b', 'i', 'sup', 'sub')):
            out[-1] = dict(out[-1], t=out[-1]['t'] + s['t'])
        else:
            out.append(dict(s))
    return out
RE_RAIZ = re.compile(
    r'(?:(?<![0-9A-Za-z)])<sup>(\d+|[a-z])</sup>)?'
    r'([√∛∜])'
    r'(?:\(([^()]*)\)|\{([^{}]*)\}|(\d+(?:[.,]\d+)*|[A-Za-z]))')
IDX_RAIZ = {'∛': '3', '∜': '4'}

def raices(h):
    def f(m):
        idx = m.group(1) or IDX_RAIZ.get(m.group(2), '')
        rad = m.group(3) or m.group(4) or m.group(5)
        i = '<sup class="rad-i">%s</sup>' % idx if idx else ''
        return ('<span class="rad">%s<span class="rad-s">√</span>'
                '<span class="rad-c">%s</span></span>' % (i, rad))
    return RE_RAIZ.sub(f, h)

LOGICOS = '∧∨¬⇒⇔⇐↔→≡∀∃∴'
RE_LOGICO = re.compile('[%s]' % LOGICOS)
ATAJOS_LOGICA = [
    (re.compile(r'&lt;=&gt;'), '⇔'),
    (re.compile(r'&lt;-&gt;'), '↔'),
    (re.compile(r'=&gt;'), '⇒'),
    (re.compile(r'/\\'), '∧'),
    (re.compile(r'\\/'), '∨'),
    (re.compile(r'~(?=[A-Za-z(])'), '¬'),
]
SYM_SYMBOL = {
    0xD9: '∧', 0xDA: '∨', 0xD8: '¬', 0xDE: '⇒', 0xDB: '⇔', 0xDC: '⇐',
    0xAB: '↔', 0xAE: '→', 0xAC: '←', 0x22: '∀', 0x24: '∃', 0x5C: '∴',
    0xBA: '≡', 0xB9: '≠', 0xA3: '≤', 0xB3: '≥', 0xB1: '±', 0xB4: '×',
    0xB8: '÷', 0xCE: '∈', 0xCF: '∉', 0xC7: '∩', 0xC8: '∪', 0xCC: '⊂',
    0xCD: '⊆', 0xC6: '∅', 0xA5: '∞', 0xD6: '√',
}


def simbolos(t):
    for rx, s in ATAJOS_LOGICA:
        t = rx.sub(s, t)
    return RE_LOGICO.sub(lambda m: '<span class="lg">%s</span>' % m.group(0), t)

def numeros(txt):
    t = txt.replace('–', '-')
    t = re.sub(r'(\d)\s+(?:a|al|hasta)\s+(\d)', r'\1-\2', t, flags=re.I)
    out = set()
    for a, b in re.findall(r'(\d+)\s*-\s*(\d+)', t):
        out.update(range(int(a), int(b) + 1))
    t = re.sub(r'\d+\s*-\s*\d+', '', t)
    out.update(int(x) for x in re.findall(r'\d+', t))
    return out


def separar_mal(h):
    ms = list(re.finditer(r'(?:^|(?<=[\s>]))([A-D])\)\s*', h))
    out = ['', '', '', '']
    for i, m in enumerate(ms):
        fin = ms[i + 1].start() if i + 1 < len(ms) else len(h)
        t = re.sub(r'(<br>)+$', '', h[m.end():fin].strip()).strip()
        out['ABCD'.index(m.group(1))] = t
    return out


def sin_tildes(s):
    return ''.join(c for c in unicodedata.normalize('NFD', s) if unicodedata.category(c) != 'Mn')


def aviso(ruta, msg, nivel='error'):
    print('::%s file=%s::%s' % (nivel, ruta, msg))
    AVISOS.append((nivel, str(ruta), msg))


def marcado(el, nombre):
    e = el.find(qn(nombre))
    if e is None:
        return False
    return e.get(qn('w:val')) not in ('0', 'false', 'off')


def guardar_imagen(doc, rid, carpeta_img, prefijo, ruta):
    parte = doc.part.related_parts.get(rid)
    if parte is None:
        return None
    datos = parte.blob
    ext = Path(str(parte.partname)).suffix.lower() or '.png'
    if ext in ('.emf', '.wmf'):
        aviso(ruta, 'Hay una imagen en formato %s que los navegadores no muestran. Vuelve a pegarla como PNG.' % ext)
        return None
    nombre = '%s_%s%s' % (prefijo, hashlib.md5(datos).hexdigest()[:8], ext)
    carpeta_img.mkdir(parents=True, exist_ok=True)
    (carpeta_img / nombre).write_bytes(datos)
    return (carpeta_img / nombre).as_posix()

def segmentos(p, doc, carpeta_img, prefijo, ruta):
    segs = []
    if next(p.iter(M_OMATH), None) is not None:
        aviso(ruta, 'Hay una ecuación de Word (editor de ecuaciones): no se puede leer. Escríbela como texto (x^2, 3/4) o pégala como imagen.', 'warning')
    for r in p.iter(qn('w:r')):
        fmt = {'b': False, 'i': False, 'sup': False, 'sub': False}
        rpr = r.find(qn('w:rPr'))
        if rpr is not None:
            fmt['b'] = marcado(rpr, 'w:b')
            fmt['i'] = marcado(rpr, 'w:i')
            va = rpr.find(qn('w:vertAlign'))
            if va is not None:
                v = va.get(qn('w:val'))
                fmt['sup'] = v == 'superscript'
                fmt['sub'] = v == 'subscript'
        for ch in r:
            tag = ch.tag
            if tag == qn('w:t'):
                segs.append(dict(fmt, t=ch.text or ''))
            elif tag == qn('w:tab'):
                segs.append(dict(fmt, t=' '))
            elif tag in (qn('w:br'), qn('w:cr')):
                segs.append(dict(fmt, t='\n'))
            elif tag == qn('w:noBreakHyphen'):
                segs.append(dict(fmt, t='-'))
            elif tag == qn('w:sym'):
                fuente = (ch.get(qn('w:font')) or '').lower()
                try:
                    cod = int(ch.get(qn('w:char')) or '0', 16)
                except ValueError:
                    cod = 0
                if fuente == 'symbol':
                    simb = SYM_SYMBOL.get(cod & 0xFF)
                elif 'wingding' in fuente or 'webding' in fuente:
                    simb = None
                else:
                    simb = chr(cod) if 0 < cod < 0xF000 else None
                if simb:
                    segs.append(dict(fmt, t=simb))
                else:
                    aviso(ruta, 'Hay un símbolo de Word (fuente %s, código %s) que no se reconoce. '
                          'Reemplázalo con Insertar > Símbolo, fuente "Cambria Math".' % (fuente or '?', ch.get(qn('w:char'))), 'warning')
            elif tag == qn('w:drawing'):
                for b in ch.iter(A_BLIP):
                    rid = b.get(R_EMBED)
                    ruta_img = guardar_imagen(doc, rid, carpeta_img, prefijo, ruta) if rid else None
                    if ruta_img:
                        segs.append({'img': ruta_img})
            elif tag == qn('w:pict'):
                for b in ch.iter(V_IMAGEDATA):
                    rid = b.get(R_ID)
                    ruta_img = guardar_imagen(doc, rid, carpeta_img, prefijo, ruta) if rid else None
                    if ruta_img:
                        segs.append({'img': ruta_img})
    return segs


def texto_plano(segs):
    return ''.join(s['t'] for s in segs if 't' in s)


def quitar_prefijo(segs, n):
    out = []
    for s in segs:
        if n > 0 and 't' in s:
            k = min(n, len(s['t']))
            s = dict(s)
            s['t'] = s['t'][k:]
            n -= k
        out.append(s)
    return out


def limpiar(segs):
    out = []
    for s in segs:
        if 't' in s:
            s = dict(s)
            s['t'] = re.sub(r'[ \t\u00a0]+', ' ', s['t'])
        out.append(s)
    for s in out:
        if 't' in s:
            s['t'] = s['t'].lstrip()
            if s['t']:
                break
        else:
            break
    for s in reversed(out):
        if 't' in s:
            s['t'] = s['t'].rstrip()
            if s['t']:
                break
        else:
            break
    return [s for s in out if 'img' in s or s['t']]


def a_html(segs):
    partes = []
    for s in unir(limpiar(segs)):
        if 'img' in s:
            partes.append('<img src="%s" alt="">' % s['img'])
            continue
        t = html.escape(s['t'], quote=False)
        t = t.replace('\n', '<br>')
        if s['sup']:
            if t.strip():
                t = '<sup>%s</sup>' % t
        else:
            t = exp_html(simbolos(t))
        if s['sub']:
            t = '<sub>%s</sub>' % t
        if s['b']:
            t = '<b>%s</b>' % t
        if s['i']:
            t = '<i>%s</i>' % t
        partes.append(t)
        return raices(''.join(partes))


def tabla_html(tbl, doc, carpeta_img, prefijo, ruta):
    filas = []
    for i, row in enumerate(tbl.rows):
        celdas = []
        for c in row.cells:
            trozos = [a_html(segmentos(p._p, doc, carpeta_img, prefijo, ruta)) for p in c.paragraphs]
            txt = '<br>'.join(t for t in trozos if t)
            tag = 'th' if i == 0 else 'td'
            celdas.append('<%s>%s</%s>' % (tag, txt, tag))
        filas.append('<tr>%s</tr>' % ''.join(celdas))
    return '<div class="tabla-ex"><table class="doc-table">%s</table></div>' % ''.join(filas)


def agregar(q, destino, h):
    if not h:
        return
    if destino == 'texto':
        q['texto'] += ('<br>' if q['texto'] else '') + h
    elif destino in (0, 1, 2, 3):
        q['opciones'][destino] += ('<br>' if q['opciones'][destino] else '') + h
    elif destino == 'ok':
        q['retroOk'] += ('<br>' if q['retroOk'] else '') + h
    elif destino == 'mal':
        q['retroMal'] += ('<br>' if q['retroMal'] else '') + h


def validar(q, ruta):
    ok = True
    for k, o in enumerate(q['opciones']):
        if not o.strip():
            aviso(ruta, 'Pregunta %s: falta la opción %s.' % (q['n'], 'ABCD'[k]))
            ok = False
    if q['correcta'] is None:
        aviso(ruta, 'Pregunta %s: falta la línea "Respuesta correcta: X".' % q['n'])
        ok = False
    if not q['texto'].strip():
        aviso(ruta, 'Pregunta %s: el enunciado está vacío.' % q['n'])
        ok = False
    if not q['retroOk'] or not q['retroMal']:
        aviso(ruta, 'Pregunta %s: falta una justificación (correcta o incorrecta).' % q['n'], 'warning')
    return ok


def leer_examen(ruta, prefijo, carpeta_img):
    doc = Document(str(ruta))
    minutos = None
    preguntas = []
    q = None
    destino = None
    estado = None
    ctx_buf = []
    ctx_prev = ''
    mismo = False
    ctx_nums = set()
    ctx_por_n = {}
    ok_total = True

    def cerrar():
        nonlocal ok_total
        if q is not None:
            q['_ok'] = validar(q, ruta)
            ok_total = ok_total and q['_ok']

    for el in doc.element.body.iterchildren():
        if el.tag == qn('w:tbl'):
            h = tabla_html(Table(el, doc), doc, carpeta_img, prefijo, ruta)
            if estado == 'CTX':
                ctx_buf.append(h)
            elif q is not None:
                agregar(q, destino, h)
            continue
        if el.tag != qn('w:p'):
            continue
        segs = segmentos(el, doc, carpeta_img, prefijo, ruta)
        plano = texto_plano(segs)
        if not plano.strip() and not any('img' in s for s in segs):
            continue

        m = RE_MIN.match(plano)
        if m:
            minutos = int(m.group(1))
            continue
        if q is None and RE_OMITIR.match(plano):
            continue
        m = RE_SIT.match(plano)
        if m:
            estado = 'CTX'
            ctx_buf = []
            ctx_nums = numeros(m.group(1))
            h = a_html(quitar_prefijo(segs, m.end()))
            if h:
                ctx_buf.append(h)
            continue
        m = RE_CTX.match(plano)
        if m:
            estado = 'CTX'
            ctx_buf = []
            h = a_html(quitar_prefijo(segs, m.end()))
            if h:
                ctx_buf.append(h)
            continue
        if RE_MISMO.match(plano):
            mismo = True
            continue
        m = RE_PREG.match(plano)
        if m:
            cerrar()
            n_preg = int(m.group(1))
            if ctx_buf and ctx_nums:
                for k in ctx_nums:
                    ctx_por_n[k] = '<br>'.join(ctx_buf)
                ctx_buf = []
                ctx_nums = set()
            if n_preg in ctx_por_n:
                contexto = ctx_por_n[n_preg]
            elif ctx_buf:
                contexto = '<br>'.join(ctx_buf)
            elif mismo:
                contexto = ctx_prev
            else:
                contexto = ''
            q = {'n': n_preg, 'contexto': contexto, 'texto': a_html(quitar_prefijo(segs, m.end())),
                 'opciones': ['', '', '', ''], 'correcta': None, 'retroOk': '', 'retroMal': ''}
            preguntas.append(q)
            ctx_prev = contexto
            ctx_buf = []
            mismo = False
            estado = 'Q'
            destino = 'texto'
            continue
        if estado == 'CTX':
            ctx_buf.append(a_html(segs))
            continue
        if q is None:
            continue

        if destino in ('texto', 0, 1, 2, 3):
            siguiente = 0 if destino == 'texto' else destino + 1
            m = RE_OPC.match(plano)
            if m and siguiente < 4 and m.group(1).upper() == 'ABCD'[siguiente]:
                destino = siguiente
                agregar(q, destino, a_html(quitar_prefijo(segs, m.end())))
                continue
            m = RE_RESP.match(plano)
            if m:
                q['correcta'] = 'ABCD'.index(m.group(1).upper())
                destino = 'resp'
                continue
        m = RE_RESP.match(plano)
        if m:
            q['correcta'] = 'ABCD'.index(m.group(1).upper())
            destino = 'resp'
            continue
        m = RE_JC.match(plano)
        if m:
            destino = 'ok'
            agregar(q, destino, a_html(quitar_prefijo(segs, m.end())))
            continue
        m = RE_JI.match(plano)
        if m:
            destino = 'mal'
            agregar(q, destino, a_html(quitar_prefijo(segs, m.end())))
            continue
        if destino != 'resp':
            agregar(q, destino, a_html(segs))
    cerrar()

    if not preguntas:
        aviso(ruta, 'No se encontró ninguna pregunta (deben empezar con "Pregunta 1:").')
        return None
    if minutos is None:
        aviso(ruta, 'Falta la línea "Minutos: 40". Se usarán 40 minutos.', 'warning')
        minutos = 40
    if not ok_total:
        return None
    for x in preguntas:
        x.pop('_ok', None)
        x['retroOpc'] = separar_mal(x['retroMal'])
    return {'minutos': minutos, 'preguntas': preguntas}


def construir_ev(ev, ident, info):
    titulos = ev.get('niveles', {})
    niveles = {}
    for n in NIVELES:
        d = {'titulo': titulos.get(n) or NOMBRE_NIVEL[n], 'disponible': False}
        if (ident, n) in info:
            d.update(info[(ident, n)])
            d['disponible'] = True
        niveles[n] = d
    return {'id': ident, 'guia': ev.get('guia'), 'codigo': ev.get('codigo', ident.upper()),
            'titulo': ev.get('titulo', ident.upper()), 'lema': ev.get('lema', ''), 'niveles': niveles}


def asignaturas():
    p = Path('content/asignaturas.json')
    if p.exists():
        try:
            lista = [a['id'] for a in json.loads(p.read_text(encoding='utf-8')).get('asignaturas', [])]
            if lista:
                return lista
        except Exception as e:
            aviso(p, 'asignaturas.json no es un JSON válido: %s' % e)
    return ['matematicas']


def rutas(asig):
    if asig == 'matematicas':
        return Path('examenes_fuente'), Path('content/examenes')
    return Path('asignaturas') / asig / 'examenes_fuente', Path('content') / asig / 'examenes'


def procesar(asig):
    fuente, salida = rutas(asig)
    if salida.exists():
        shutil.rmtree(salida)
    salida.mkdir(parents=True, exist_ok=True)
    grados = {}
    total = 0
    for gdir in sorted(fuente.glob('g*')) if fuente.exists() else []:
        mg = re.match(r'g(\d+)$', gdir.name)
        if not mg or not gdir.is_dir():
            continue
        fuente_idx = {}
        pidx = gdir / 'indice.json'
        if pidx.exists():
            try:
                fuente_idx = json.loads(pidx.read_text(encoding='utf-8'))
            except Exception as e:
                aviso(pidx, 'indice.json no es un JSON válido: %s' % e)
        info = {}
        carpeta_img = salida / gdir.name / 'img'
        (salida / gdir.name).mkdir(parents=True, exist_ok=True)
        for f in sorted(gdir.glob('*.docx')):
            if f.name.startswith('~$'):
                continue
            m = re.match(r'^(S\d+-E\d+)[_\s\-]+(Facil|Medio|Dificil)$', sin_tildes(f.stem), re.I)
            if not m:
                aviso(f, 'Nombre no válido. Debe ser como S1-E1_Facil.docx (Facil, Medio o Dificil, sin tildes).')
                continue
            codigo, nivel = m.group(1).upper(), m.group(2).lower()
            ident = codigo.lower()
            try:
                ex = leer_examen(f, '%s_%s' % (ident, nivel), carpeta_img)
            except Exception as e:
                aviso(f, 'No se pudo leer el archivo: %s' % e)
                continue
            if ex is None:
                continue
            archivo = salida / gdir.name / ('%s_%s.json' % (ident, nivel))
            datos = {'id': ident, 'codigo': codigo, 'nivel': nivel, 'minutos': ex['minutos'], 'preguntas': ex['preguntas']}
            archivo.write_text(json.dumps(datos, ensure_ascii=False, indent=1), encoding='utf-8')
            info[(ident, nivel)] = {'archivo': archivo.as_posix(), 'preguntas': len(ex['preguntas']), 'minutos': ex['minutos']}
            total += 1

        evaluaciones = []
        vistos = set()
        for ev in fuente_idx.get('evaluaciones', []):
            ident = str(ev.get('id') or ev.get('codigo', '')).lower()
            vistos.add(ident)
            evaluaciones.append(construir_ev(ev, ident, info))
        for ident in sorted({k[0] for k in info} - vistos):
            evaluaciones.append(construir_ev({'codigo': ident.upper(), 'titulo': ident.upper()}, ident, info))
        grados[str(int(mg.group(1)))] = {
            'desbloqueo': fuente_idx.get('desbloqueo', True),
            'guias': fuente_idx.get('guias', []),
            'notaMinima': fuente_idx.get('nota_minima', 3.0),
            'evaluaciones': evaluaciones}
    indice = {'generado': time.strftime('%Y-%m-%d %H:%M'), 'asignatura': asig, 'grados': grados}
    (salida / 'indice.json').write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding='utf-8')
    return total


def main():
    total = 0
    for asig in asignaturas():
        n = procesar(asig)
        print('Examenes publicados en %s: %d' % (asig, n))
        total += n
    errores = [a for a in AVISOS if a[0] == 'error']
    print('Examenes publicados:', total, '| con error (no publicados):', len(errores))


if __name__ == '__main__':
    main()
