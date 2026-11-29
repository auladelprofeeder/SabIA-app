"""Divide cada PDF de guias_fuente/gNN/<tema>/<guia>.pdf en partes y crea el indice de guias.

Matematicas (como siempre):
  entrada: guias_fuente/gNN/<tema>/<guia>.pdf
  salida : content/guias/...  y  content/indice.json
Otras asignaturas (geometria, estadistica, fisica...):
  entrada: asignaturas/<asignatura>/guias_fuente/gNN/<tema>/<guia>.pdf
  salida : content/<asignatura>/guias/...  y  content/<asignatura>/indice.json
La lista de asignaturas se lee de content/asignaturas.json.
"""
import json, re, shutil, time
from pathlib import Path
from pypdf import PdfReader, PdfWriter

PAGS_POR_PARTE = 5


def bonito(nombre):
    t = re.sub(r'^\d+[_\-\s]+', '', nombre).replace('_', ' ').replace('-', ' ').strip()
    return t[:1].upper() + t[1:]


def asignaturas():
    p = Path('content/asignaturas.json')
    if p.exists():
        try:
            lista = [a['id'] for a in json.loads(p.read_text(encoding='utf-8')).get('asignaturas', [])]
            if lista:
                return lista
        except Exception as e:
            print('::warning::asignaturas.json no es valido:', e)
    return ['matematicas']


def rutas(asig):
    if asig == 'matematicas':
        return Path('guias_fuente'), Path('content/guias'), Path('content/indice.json')
    return (Path('asignaturas') / asig / 'guias_fuente', Path('content') / asig / 'guias',
            Path('content') / asig / 'indice.json')


def procesar(asig):
    fuente, salida, destino = rutas(asig)
    indice = {'generado': time.strftime('%Y-%m-%d %H:%M'), 'asignatura': asig, 'grados': {}}
    if salida.exists():
        shutil.rmtree(salida)
    for gdir in sorted(fuente.glob('g*')) if fuente.exists() else []:
        m = re.match(r'g(\d+)$', gdir.name)
        if not m or not gdir.is_dir():
            continue
        temas = []
        for tdir in sorted(p for p in gdir.iterdir() if p.is_dir()):
            guias = []
            for pdf in sorted(tdir.glob('*.pdf')):
                lector = PdfReader(str(pdf))
                n = len(lector.pages)
                base = salida / gdir.name / tdir.name / pdf.stem
                base.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(pdf, base / 'completo.pdf')
                partes = []
                for ini in range(0, n, PAGS_POR_PARTE):
                    w = PdfWriter()
                    fin = min(ini + PAGS_POR_PARTE, n)
                    for k in range(ini, fin):
                        w.add_page(lector.pages[k])
                    f = base / ('parte%d.pdf' % (len(partes) + 1))
                    with open(f, 'wb') as fh:
                        w.write(fh)
                    partes.append({'archivo': f.as_posix(), 'desde': ini + 1, 'hasta': fin,
                                   'kb': max(1, round(f.stat().st_size / 1024))})
                guias.append({'id': pdf.stem, 'titulo': bonito(pdf.stem), 'paginas': n,
                              'completo': (base / 'completo.pdf').as_posix(),
                              'kb': round((base / 'completo.pdf').stat().st_size / 1024), 'partes': partes})
            if guias:
                temas.append({'id': tdir.name, 'titulo': bonito(tdir.name), 'guias': guias})
        indice['grados'][str(int(m.group(1)))] = {'temas': temas}
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding='utf-8')
    return sum(len(t['guias']) for g in indice['grados'].values() for t in g['temas'])


def main():
    total = 0
    for asig in asignaturas():
        n = procesar(asig)
        print('Guias procesadas en %s: %d' % (asig, n))
        total += n
    print('Guias procesadas (total):', total)


if __name__ == '__main__':
    main()
