#!/usr/bin/env python3
"""Troca a luz de um vídeo de pessoa falando, no seu próprio computador.

Muda só luz, cor e sombra. Rosto, corpo e movimento continuam os da gravação.
O vídeo não é enviado para lugar nenhum: a internet só é usada para baixar 3 modelos abertos, uma vez.

  python luz.py preparar
  python luz.py foto  meu-video.mp4 --tempo 3                 (as 6 luzes em uma imagem)
  python luz.py foto  meu-video.mp4 --tempo 3 --luz neon      (antes e depois de uma luz)
  python luz.py video meu-video.mp4 --luz neon                (o vídeo inteiro)

Feito por Theyllon Bonfim (@theyllonrb) com o Claude.
"""
import argparse, os, re, subprocess, sys, time, unicodedata, urllib.request
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault('OPENCV_LOG_LEVEL', 'ERROR')
try:
    import numpy as np, cv2, onnxruntime as ort, imageio_ffmpeg, PIL
except ImportError as e:
    sys.exit(f'Falta instalar uma parte ({e.name}). Rode: python -m pip install numpy pillow opencv-contrib-python-headless onnxruntime imageio-ffmpeg')

AQUI = Path(__file__).resolve().parent
MODELOS = {
    'pessoa.onnx': ('https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx', 14975696),
    'relevo.onnx': ('https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx', 99060839),
    'rosto.onnx': ('https://media.githubusercontent.com/media/opencv/opencv_zoo/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx', 232589),
}
F = np.float32
C = lambda *a: np.array(a, F)

# p: manchas de luz na parede | s: cor da sombra | k: luz principal (direção, cor) | q: onde ela bate
# r, r2: segunda luz, pelos lados | jan: sol entrando pela janela
LUZES = {
    'noite-azul': dict(nome='Noite azul', p=[(.60, (760, 620, 560, 640), (.07, .20, .78))], s=(.018, .036, .100), k=((-.70, -.20, .60, .08), (2.35, 1.36, .78)), q=(400, 770, 290, 320), r=((1, -.15, .28, .03), (.05, .20, .80))),
    'fim-de-tarde': dict(nome='Fim de tarde', p=[(.20, (80, 700, 700, 800), (1, .60, .30))], jan=(2.2, 1.12, .40), s=(.036, .056, .058), k=((-.86, -.30, .42, .08), (2.60, 1.58, .88)), q=(380, 770, 330, 380), r=((.8, 0, .5, .2), (.03, .06, .07))),
    'softbox': dict(nome='Softbox', p=[(.62, (250, 820, 430, 560), (.50, .80, .86))], s=(.050, .078, .090), k=((-.80, -.42, .52, .12), (2.15, 1.78, 1.42)), q=(400, 740, 300, 330), r=((.9, -.1, .4, .1), (.04, .10, .13))),
    'neon': dict(nome='Neon', p=[(.80, (-40, 760, 430, 620), (.95, .05, .30)), (.95, (1120, 760, 470, 640), (.05, .16, 1))], s=(.060, .028, .105), k=((-.45, -.45, .75, .16), (1.42, 1.12, 1.08)), q=(430, 730, 230, 270), r=((1, -.15, .30, .05), (.07, .26, 1.35)), r2=((-1, -.15, .30, .05), (1.25, .05, .28))),
    'janela': dict(nome='Janela', p=[(.95, (-60, 640, 560, 900), (.78, .95, 1)), (.14, (700, 800, 600, 600), (.6, .8, .9))], s=(.075, .100, .115), k=((-.88, -.28, .44, .18), (2.05, 2.0, 1.95)), q=(330, 820, 430, 470), r=((.8, 0, .5, .2), (.05, .07, .085))),
    'estudio-escuro': dict(nome='Estúdio escuro', p=[(.30, (860, 700, 330, 520), (.34, .66, .80))], s=(.018, .030, .037), k=((-.95, -.40, .32, .02), (2.9, 2.35, 1.85)), q=(390, 740, 270, 330), r=((1, -.2, .22, .02), (.10, .27, .36))),
}
# As luzes foram desenhadas num quadro 1080x1920 com o rosto neste ponto e nesta largura.
REF = dict(x=456., y=712., w=184.)


# ---------- utilidades ----------
def rampa(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def borra(x, s):
    """Desfoque grande feito em tamanho reduzido (mesmo resultado, bem mais rápido)."""
    k = max(1, int(s // 5))
    h, w = x.shape[:2]
    if k == 1:
        return cv2.GaussianBlur(x, (0, 0), s)
    p = cv2.resize(x, (max(2, w // k), max(2, h // k)), interpolation=cv2.INTER_AREA)
    return cv2.resize(cv2.GaussianBlur(p, (0, 0), s / k), (w, h), interpolation=cv2.INTER_LINEAR)


def preparar():
    pasta = AQUI / 'modelos'
    pasta.mkdir(exist_ok=True)
    for nome, (url, tam) in MODELOS.items():
        arq = pasta / nome
        if arq.exists() and arq.stat().st_size == tam:
            continue
        print(f'Baixando {nome} ({tam / 2**20:.0f} MB), só na primeira vez...', flush=True)
        tmp = arq.with_suffix('.parte')
        pedido = urllib.request.Request(url, headers={'User-Agent': 'luz.py'})
        with urllib.request.urlopen(pedido, timeout=60) as r, open(tmp, 'wb') as s:
            while b := r.read(1 << 20):
                s.write(b)
        if tmp.stat().st_size != tam:
            tmp.unlink()
            sys.exit(f'O arquivo {nome} chegou incompleto. Rode de novo.')
        tmp.replace(arq)
    return pasta


def sessao(nome, fios):
    o = ort.SessionOptions()
    o.intra_op_num_threads = fios
    o.log_severity_level = 3
    return ort.InferenceSession(str(preparar() / nome), o, providers=['CPUExecutionProvider'])


# ---------- vídeo ----------
class Video:
    def __init__(s, arq, maior):
        s.arq, s.ff = str(arq), imageio_ffmpeg.get_ffmpeg_exe()
        info = subprocess.run([s.ff, '-hide_banner', '-i', s.arq], capture_output=True, text=True, encoding='utf8', errors='replace').stderr
        linha = next((l for l in info.splitlines() if 'Video:' in l and 'attached pic' not in l), None)
        if not linha:
            sys.exit('Não achei vídeo nesse arquivo.')
        s.foto = Path(s.arq).suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp', '.bmp')
        m = re.search(r'Duration: (\d+):(\d+):([\d.]+)', info)
        s.dur = int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m and not s.foto else 0
        m = re.search(r'([\d.]+) fps', linha)
        s.fps = float(m[1]) if m else 30.
        if s.fps > 31:
            s.fps = s.fps / 2 if s.fps <= 61 else 30.
        s.som = 'Audio:' in info
        filtro = f"scale='if(gt(iw,ih),min({maior},iw),-2)':'if(gt(iw,ih),-2,min({maior},ih))':flags=area,scale='trunc(iw/2)*2':'trunc(ih/2)*2'"
        if re.search('arib-std-b67|smpte2084', linha):   # HDR do iPhone: converte para a cor normal
            tem = subprocess.run([s.ff, '-hide_banner', '-filters'], capture_output=True, text=True).stdout
            if ' zscale ' in tem:
                filtro = 'zscale=t=linear:npl=203,format=gbrpf32le,zscale=p=bt709,tonemap=mobius:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p,' + filtro
            else:
                print('Aviso: este vídeo é HDR e a cor pode mudar um pouco. Se puder, grave com o HDR desligado.')
        s.filtro = filtro
        q = subprocess.run([s.ff, '-v', 'error', '-i', s.arq, '-vf', filtro, '-frames:v', '1', '-f', 'image2pipe', '-c:v', 'png', '-'], capture_output=True).stdout
        img = cv2.imdecode(np.frombuffer(q, np.uint8), 1) if q else None
        if img is None:
            sys.exit('Não consegui ler esse vídeo.')
        s.h, s.w = img.shape[:2]

    def quadros(s, ini=0., dur=None, fps=None, w=None):
        w = w or s.w
        h = int(round(s.h * w / s.w / 2)) * 2 if w != s.w else s.h
        cmd = [s.ff, '-v', 'error']
        if ini and not s.foto:
            cmd += ['-ss', f'{ini:.3f}']
        cmd += ['-i', s.arq]
        if dur:
            cmd += ['-t', f'{dur:.3f}']
        vf = s.filtro + (f',scale={w}:{h}' if w != s.w else '') + ('' if s.foto else f',fps={fps or s.fps}')
        p = subprocess.Popen(cmd + ['-map', '0:v:0', '-vf', vf, '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-'], stdout=subprocess.PIPE, bufsize=w * h * 3)
        try:
            while len(b := p.stdout.read(w * h * 3)) == w * h * 3:
                yield np.frombuffer(b, np.uint8).reshape(h, w, 3)
        finally:
            p.stdout.close()
            p.kill()
            p.wait()


# ---------- análise ----------
class Pessoa:
    """Recorte da pessoa, com memória entre os quadros (a borda não treme)."""
    def __init__(s, fios):
        s.s, s.m = sessao('pessoa.onnx', fios), [np.zeros((1, 1, 1, 1), F)] * 4

    def __call__(s, f):
        x = cv2.cvtColor(f, cv2.COLOR_BGR2RGB).transpose(2, 0, 1)[None].astype(F) / 255
        red = np.array([min(1., 512 / max(f.shape[:2]))], F)
        fg, a, *s.m = s.s.run(None, {'src': x, 'r1i': s.m[0], 'r2i': s.m[1], 'r3i': s.m[2], 'r4i': s.m[3], 'downsample_ratio': red})
        return fg[0].transpose(1, 2, 0), a[0, 0]


class Relevo:
    """Distância de cada ponto até a câmera: é o que dá volume à luz."""
    def __init__(s, fios):
        s.s = sessao('relevo.onnx', fios)
        s.nome = s.s.get_inputs()[0].name

    def __call__(s, f):
        h, w = f.shape[:2]
        e = 518 / max(h, w)
        x = cv2.resize(f, (max(14, round(w * e / 14) * 14), max(14, round(h * e / 14) * 14)), interpolation=cv2.INTER_AREA)[..., ::-1].astype(F) / 255
        x = ((x - C(.485, .456, .406)) / C(.229, .224, .225)).transpose(2, 0, 1)[None]
        return s.s.run(None, {s.nome: x})[0][0].astype(F)


def acha_rostos(v, ini, dur, espelha):
    """Onde está o rosto ao longo do vídeo, já suavizado, em fração da largura e da altura."""
    w = min(480, v.w) // 2 * 2
    h = int(round(v.h * w / v.w / 2)) * 2
    d = cv2.FaceDetectorYN.create(str(preparar() / 'rosto.onnx'), '', (w, h), .6)
    P = []
    for f in v.quadros(ini, dur, fps=5, w=w):
        _, r = d.detect(np.ascontiguousarray(f[:, ::-1] if espelha else f))
        if r is None:
            P.append(None)
        else:
            x, y, a, b = max(r, key=lambda q: q[2] * q[3])[:4]
            P.append((((x + a / 2) / w), ((y + b / 2) / h), a / w))
    bons = [i for i, p in enumerate(P) if p]
    if not bons:
        return None
    T = np.array([np.interp(range(len(P)), bons, [P[i][k] for i in bons]) for k in range(3)])
    if len(P) > 1:
        n = min(5, len(P) - 1)
        T = np.array([cv2.GaussianBlur(np.pad(t, n, mode='edge')[None].astype(F), (0, 0), 1.6)[0][n:-n] for t in T])
        T[2] = np.median(T[2]) * .5 + T[2] * .5
    return T


# ---------- luz ----------
class Cena:
    """Contas que servem para o vídeo inteiro."""
    def __init__(s, w, h):
        s.w, s.h = w, h
        s.k = max(1, round(max(w, h) / 640))          # a luz é macia: é calculada pequena e ampliada
        s.lw, s.lh = w // s.k, h // s.k
        s.yy, s.xx = np.mgrid[0:s.lh, 0:s.lw].astype(F)
        s.xx, s.yy = (s.xx + .5) * w / s.lw, (s.yy + .5) * h / s.lh
        im = np.zeros((1920, 1080), F)
        for i in range(3):
            for j in range(4):
                cv2.rectangle(im, (560 + i * 165, 330 + j * 200), (560 + i * 165 + 142, 330 + j * 200 + 176), 1, -1)
        s.jan = cv2.GaussianBlur(cv2.warpAffine(im, np.float32([[1, -.16, 170], [.34, 1, -250]]), (1080, 1920)), (0, 0), 11)

    def peq(s, x): return cv2.resize(x, (s.lw, s.lh), interpolation=cv2.INTER_AREA)
    def gra(s, x): return cv2.resize(x, (s.w, s.h), interpolation=cv2.INTER_LINEAR)


def mancha(x, y, g): return np.exp(-((x - g[0]) / g[2]) ** 2 - ((y - g[1]) / g[3]) ** 2)


def suave(n, l):
    x, y, w, env = l
    return np.clip(((n[0] * x + n[1] * y + n[2] * w) / np.sqrt(x * x + y * y + w * w) + env) / (1 + env), 0, None)


LUT = ((np.arange(256) / 255) ** 2.2).astype(F)


def analisa(c, f, fg, a, relevo, rosto):
    """Separa pessoa, parede e objetos, e tira a cor da parede da borda da pessoa."""
    fx, fy, fw = rosto[0] * c.w, rosto[1] * c.h, rosto[2] * c.w
    e = fw / REF['w']
    z, volume = relevo
    el = e / c.k                                      # escala no tamanho reduzido
    lin = LUT[f][..., ::-1]
    a = np.clip((a - .04) / .92, 0, 1)
    Fg = np.where((a > .98)[..., None], lin, np.clip(fg, 0, 1) ** 2.2).astype(F)
    # a borda não pode ser mais clara que o lado de dentro: tira o resto da parede clara no cabelo e nos ombros
    n = max(1, round(5 * e))
    miolo = cv2.erode((a > .97).astype(F), np.ones((2 * n + 1, 2 * n + 1), np.uint8))
    dentro = cv2.GaussianBlur(miolo[..., None] * lin, (0, 0), 2.2 * n)
    peso = cv2.GaussianBlur(miolo, (0, 0), 2.2 * n)
    teto = np.where((peso > .004)[..., None], dentro / np.maximum(peso, .004)[..., None] * 1.2 + .008, 1.)
    faixa = cv2.GaussianBlur(1 - miolo, (0, 0), max(.8, .6 * n))[..., None]
    Fg = Fg * (1 - faixa) + np.minimum(Fg, teto) * faixa
    a = np.clip((a - .10) / .88, 0, 1)
    al, ll = c.peq(a), c.peq(lin)
    # relevo só de dentro da pessoa: nada acende no contorno
    zl = cv2.resize(z, (c.lw, c.lh), interpolation=cv2.INTER_CUBIC)
    d = (al > .6).astype(F)
    s1, s2 = max(.8, 13 * el), max(2., 45 * el)
    largo = borra(zl * d, s2) / np.maximum(borra(d, s2), .01)
    zi = (borra(zl * d, s1) + .2 * largo) / (borra(d, s1) + .2)
    gx = np.clip(-cv2.Sobel(zi, cv2.CV_32F, 1, 0, ksize=3) / 8 * 620 * el * volume, -1.6, 1.6)
    gy = np.clip(-cv2.Sobel(zi, cv2.CV_32F, 0, 1, ksize=3) / 8 * 620 * el * volume, -1.6, 1.6)
    q = 1 / np.sqrt(gx * gx + gy * gy + 1)
    # objetos perto da câmera (mesa, notebook, microfone) recebem luz como objeto, não como parede
    med = float(np.median(zl[al > .6])) if d.any() else 1.
    perto = cv2.resize(rampa(med * .62, med * .84, zl) * rampa(fy + 1.0 * fw, fy + 1.6 * fw, c.yy), (c.w, c.h), interpolation=cv2.INTER_LINEAR)
    r = max(4, int(8 * e))
    perto = np.clip(cv2.ximgproc.guidedFilter(cv2.cvtColor(f, cv2.COLOR_BGR2GRAY).astype(F) / 255, perto.astype(F), r, 1e-3), 0, 1)
    # parede: guarda textura e objetos, tira a luz antiga
    borda = rampa(.02, .25, borra((al > .1).astype(F), max(1., 16 * el)))
    livre = ((al < .02) & (c.peq(perto) < .3)).astype(F)
    sg = 70 * el
    B = borra(livre[..., None] * ll, sg) / np.maximum(borra(livre, sg), 1e-3)[..., None]
    longe = np.maximum(B, .035)
    muro = np.clip(lin / c.gra(longe), .12, 1.25)
    # colado na pessoa a distância é incerta: só vale como objeto o que não tem a cor da parede
    dif = np.abs(np.log((ll + .01) / (B + .01))).max(-1)
    perto = perto * (1 - c.gra(borda * (1 - rampa(.25, .6, cv2.GaussianBlur(dif, (0, 0), max(.6, 2 * el))))))
    # corpo com brilho parecido em qualquer gravação
    L = c.peq(Fg) @ C(.21, .72, .07)
    baixo = borra(L * al, 60 * el) / np.maximum(borra(al, 60 * el), .05)
    caixa = mancha(c.xx, c.yy, (fx, fy, .5 * fw, .6 * fw)) * al
    claro = float((L * caixa).sum() / max(caixa.sum(), 1e-3))
    ganho = np.clip(.22 / np.maximum(baixo, .03), .6, 1.7) ** .35 * np.clip(.235 / max(claro, .02), .55, 2.4) ** .75
    pele = rampa(1.45, 1.95, Fg[..., 0] / np.maximum(Fg[..., 2], .01)) * rampa(.02, .06, Fg[..., 0]) * a
    pele = c.gra(borra(c.peq(pele.astype(F)) * (1 - rampa(fy + 1.0 * fw, fy + 1.35 * fw, c.yy)), max(.8, 5 * el)))
    # duas réguas: a da pessoa segue o rosto; a da parede ocupa o quadro todo
    px, py = (c.xx - fx) / e + REF['x'], (c.yy - fy) / e + REF['y']
    bx = np.where(c.xx < fx, c.xx / max(fx, 1) * REF['x'], REF['x'] + (c.xx - fx) / max(c.w - fx, 1) * (1080 - REF['x']))
    by = np.where(c.yy < fy, c.yy / max(fy, 1) * REF['y'], REF['y'] + (c.yy - fy) / max(c.h - fy, 1) * (1920 - REF['y']))
    return dict(lin=lin, a=a[..., None], al=al, Fg=Fg, muro=muro, perto=perto[..., None], n=(gx * q, gy * q, q), ganho=ganho, pele=pele[..., None], px=px, py=py, bx=bx.astype(F), by=by.astype(F), e=e)


def ilumina(c, d, l, claridade=1.):
    s, px, py, bx, by = C(*l['s']), d['px'], d['py'], d['bx'], d['by']
    cor = lambda m, q: m[..., None] * C(*q)
    par = s * .9 + sum(cor(i * mancha(bx, by, g), q) for i, g, q in l['p'])
    par = par * (.46 + .36 * np.exp(-((by - 860) / 520) ** 2))[..., None]
    if 'jan' in l:                                    # sol da janela, com a sombra da pessoa caindo na parede
        J = cv2.remap(c.jan, bx, by, cv2.INTER_LINEAR)
        dx, dy = 215 * d['e'] / c.k, 40 * d['e'] / c.k
        som = borra(cv2.warpAffine(d['al'], np.float32([[1, 0, dx], [0, 1, dy]]), (c.lw, c.lh)), max(1., 18 * d['e'] / c.k))
        par = par + cor(J * (.45 + .55 * rampa(300, 900, by)) * (1 - .85 * som), l['jan'])
    poca = (.07 + .93 * mancha(px, py, l['q'])) * (1 - .35 * rampa(520, 820, px))
    ped = cor(suave(d['n'], l['k'][0]) ** 1.15 * poca * claridade, l['k'][1]) + s * 1.15 * (.55 + .45 * d['n'][2])[..., None]
    for k in ('r', 'r2'):
        if k in l:
            ped = ped + cor(suave(d['n'], l[k][0]) ** 1.6 * (1 - .45 * rampa(1000, 1300, py)), l[k][1])
    obj = s * .9 + cor(.16 * mancha(px, py, (l['q'][0], 1250, 420, 420)), l['k'][1]) + par * .25
    vin = 1 - .30 * np.clip((((bx / 1080 - .42) ** 2 + ((by / 1920 - .42) * 1.05) ** 2) * 1.9), 0, 1.6)
    ped = ped * (d['ganho'] * vin)[..., None]
    par, obj = par * (.46 * vin)[..., None], obj * vin[..., None]
    par, ped, obj = (c.gra(x.astype(F)) for x in (par, ped, obj))
    o = d['muro'] * par * (1 - d['perto']) + d['lin'] * obj * d['perto']
    o = o * (1 - d['a']) + d['Fg'] * ped * d['a']
    o = o * (1 + o * .10) / (1 + o * .50) * 1.16
    o = np.clip(np.clip(o, 0, 1) ** (1 / 2.2) * 1.065 - .045, 0, 1)
    p = .26 * d['pele']                               # pele natural mesmo com luz colorida
    return np.clip(o * (1 - p) + (o @ C(.21, .72, .07))[..., None] * C(1.22, .96, .82) * p, 0, 1)


def bgr(o): return (o[..., ::-1] * 255 + .5).astype(np.uint8)


class Escala:
    """Deixa o relevo na mesma medida do começo ao fim (a luz não pisca) e em qualquer distância da câmera."""
    def __init__(s): s.m = None

    def __call__(s, z, rosto):
        z0, z1 = np.percentile(z, (1, 99))
        h, w = z.shape
        x, y, l = rosto[0] * w, rosto[1] * h, rosto[2] * w
        yy, xx = np.mgrid[0:h, 0:w]
        dentro = ((xx - x) / (.42 * l)) ** 2 + ((yy - y) / (.5 * l)) ** 2 < 1
        g = np.hypot(*np.gradient(cv2.GaussianBlur(z, (0, 0), max(.8, .06 * l))))
        inc = float(np.median(g[dentro])) * l if dentro.sum() > 9 else .043 * (z1 - z0)
        volume = np.clip(.046 * (z1 - z0) / max(inc, 1e-4), .25, 1.4)
        n = np.array([z0, max(z1 - z0, 1e-3), volume])
        s.m = n if s.m is None else s.m * .88 + n * .12
        return ((z - s.m[0]) / s.m[1]).astype(F), float(s.m[2])


# ---------- comandos ----------
def rotulo(im, t):
    from PIL import Image, ImageDraw, ImageFont
    p = Image.fromarray(im[..., ::-1])
    n = max(18, im.shape[1] // 16)
    fonte = None
    for nome in ('segoeuib.ttf', 'arialbd.ttf', 'Arial Bold.ttf', 'Arial.ttf', 'DejaVuSans-Bold.ttf'):
        try:
            fonte = ImageFont.truetype(nome, n)
            break
        except OSError:
            pass
    if fonte is None:
        t = unicodedata.normalize('NFD', t).encode('ascii', 'ignore').decode()   # a letra embutida não tem acento
        try:
            fonte = ImageFont.load_default(n)
        except TypeError:
            fonte = ImageFont.load_default()
    d = ImageDraw.Draw(p)
    l = d.textlength(t, font=fonte)
    d.rounded_rectangle((n * .5, n * .5, n * 1.5 + l, n * 2.1), n * .4, fill=(18, 20, 23))
    d.text((n, n * .68), t, font=fonte, fill=(242, 238, 230))
    return np.asarray(p)[..., ::-1]


def fazer_foto(a):
    v = Video(a.arquivo, a.maior)
    t = min(a.tempo, max(0, v.dur - .2))
    f = next(v.quadros(t), None)
    if f is None:
        sys.exit('Não achei esse momento no vídeo.')
    esp = a.lado == 'direita'
    T = acha_rostos(v, t, .25, esp)
    if T is None:
        sys.exit('Não achei um rosto nesse momento. Tente outro com --tempo, com a pessoa de frente.')
    f = np.ascontiguousarray(f[:, ::-1]) if esp else f
    P = Pessoa(0)
    for _ in range(4):
        fg, al = P(f)
    c = Cena(v.w, v.h)
    d = analisa(c, f, fg, al, Escala()(Relevo(0)(f), T[:, 0]), T[:, 0])
    vira = lambda x: x[:, ::-1] if esp else x
    nomes = list(LUZES) if a.luz == 'todas' else [a.luz]
    R = [(vira(f), 'Original')]
    for n in nomes:
        R.append((mistura(f, bgr(ilumina(c, d, LUZES[n], a.claridade)), a.forca)[:, ::-1 if esp else 1], LUZES[n]['nome']))
    if len(nomes) > 1:
        # a original grande à esquerda, as luzes em volta, sem sobrar espaço vazio
        h = round(540 * v.h / v.w)
        R = [(cv2.resize(x, (540, h) if i else (1080, 2 * h), interpolation=cv2.INTER_AREA), t) for i, (x, t) in enumerate(R)]
    R = [rotulo(np.ascontiguousarray(x), t) for x, t in R]
    if len(R) == 7:
        im = np.hstack([R[0], np.vstack([np.hstack(R[1:4]), np.hstack(R[4:])])])
    else:
        im = np.hstack(R)
    sai = Path(a.saida or f'{Path(a.arquivo).stem}-teste-{a.luz}.jpg')
    cv2.imencode('.jpg', im, [1, 93])[1].tofile(str(sai))
    print('Pronto:', sai.resolve())


def mistura(f, o, forca):
    return o if forca >= .999 else cv2.addWeighted(o, forca, f, 1 - forca, 0)


def fazer_video(a):
    v = Video(a.arquivo, a.maior)
    if v.foto:
        sys.exit('Isso é uma foto. Use: python luz.py foto ...')
    ini, fim = a.inicio, min(a.fim or v.dur, v.dur)
    dur, esp = fim - ini, a.lado == 'direita'
    if dur <= 0:
        sys.exit('O fim precisa vir depois do início.')
    if a.luz == 'todas':
        sys.exit('Escolha uma luz: ' + ', '.join(LUZES))
    print('1 de 2: procurando o rosto...', flush=True)
    T = acha_rostos(v, ini, dur, esp)
    if T is None:
        sys.exit('Não achei um rosto nesse vídeo.')
    nf = os.cpu_count() or 4
    c, P, Z, E = Cena(v.w, v.h), Pessoa(0), Relevo(0), Escala()
    total = max(1, round(dur * v.fps))
    sai = Path(a.saida or f'{Path(a.arquivo).stem}-{a.luz}.mp4')
    if sai.resolve() == Path(a.arquivo).resolve():
        sys.exit('A saída não pode ser o próprio vídeo original.')
    tmp = sai.with_name(sai.stem + '.fazendo.mp4')
    cmd = [v.ff, '-v', 'error', '-y', '-f', 'rawvideo', '-pix_fmt', 'bgr24', '-s', f'{v.w}x{v.h}', '-r', str(v.fps), '-i', '-', '-ss', f'{ini:.3f}', '-t', f'{dur:.3f}', '-i', v.arq,
           '-map', '0:v', '-map', '1:a:0?', '-vf', 'scale=out_color_matrix=bt709,format=yuv420p', '-c:v', 'libx264', '-crf', '17', '-preset', 'veryfast', '-colorspace', 'bt709', '-color_primaries', 'bt709', '-color_trc', 'bt709',
           '-c:a', 'aac', '-b:a', '256k', '-movflags', '+faststart', str(tmp)]
    s = subprocess.Popen(cmd, stdin=subprocess.PIPE)

    def faz(f, fg, al, z, r):
        o = mistura(f, bgr(ilumina(c, analisa(c, f, fg, al, z, r), LUZES[a.luz], a.claridade)), a.forca)
        return np.ascontiguousarray(o[:, ::-1] if esp else o).tobytes()

    print(f'2 de 2: trocando a luz em {total} quadros...', flush=True)
    t0, i, z, fila, ult, antes, desde, andou = time.time(), 0, None, deque(), 0, None, 0, 0.
    cv2.setNumThreads(2)
    with ThreadPoolExecutor(max(2, min(4, nf // 2))) as ex:
        for f in v.quadros(ini, dur):
            f = np.ascontiguousarray(f[:, ::-1]) if esp else f
            j = min(i / v.fps * 5, T.shape[1] - 1)
            r = [float(np.interp(j, range(T.shape[1]), t)) for t in T]
            mini = cv2.resize(f, (48, 48), interpolation=cv2.INTER_AREA).astype(F)
            mexeu = 0. if antes is None else float(np.abs(mini - antes).mean())
            if mexeu > 9:                             # corte na gravação: começa a medir de novo
                z, E, P.m, desde = None, Escala(), [np.zeros((1, 1, 1, 1), F)] * 4, i
                P(f)
            antes = mini
            andou = max(andou, mexeu)
            if z is None or (i - desde) % 4 == 0 or (andou > 2 and (i - desde) % 2 == 0):   # parado, mede 1 a cada 4 quadros
                novo, vol = E(Z(f), r)
                k = .55 + .45 * min(1., andou / 2.5)  # em movimento, esquece o quadro anterior
                z, andou = (novo if z is None else z[0] * (1 - k) + novo * k, vol), 0.
            fg, al = P(f)
            fila.append(ex.submit(faz, f, fg, al, z, r))
            if len(fila) >= 5:
                s.stdin.write(fila.popleft().result())
            i += 1
            if time.time() - ult > 10 and i > 5:
                ult = time.time()
                falta = (ult - t0) / i * max(total - i, 0)
                print(f'   {min(99, 100 * i // total)}%  faltam uns {falta / 60:.0f} min' if falta > 90 else f'   {min(99, 100 * i // total)}%  faltam uns {falta:.0f} s', flush=True)
        while fila:
            s.stdin.write(fila.popleft().result())
    s.stdin.close()
    if s.wait():
        sys.exit('Não consegui salvar o vídeo.')
    os.replace(tmp, sai)
    print(f'Pronto em {(time.time() - t0) / 60:.1f} min: {sai.resolve()}')


def main():
    for x in (sys.stdout, sys.stderr):
        if hasattr(x, 'reconfigure'):
            x.reconfigure(encoding='utf8')
    p = argparse.ArgumentParser(description='Troca a luz de um vídeo, no seu computador.')
    sub = p.add_subparsers(dest='o', required=True)
    sub.add_parser('preparar', help='baixa os modelos (114 MB, uma vez)')
    for n in ('foto', 'video'):
        q = sub.add_parser(n)
        q.add_argument('arquivo')
        q.add_argument('--luz', default='todas', choices=[*LUZES, 'todas'])
        q.add_argument('--lado', default='esquerda', choices=['esquerda', 'direita'], help='de que lado da tela vem a luz principal')
        q.add_argument('--forca', type=float, default=1., help='0 a 1: quanto da luz nova entra')
        q.add_argument('--claridade', type=float, default=1., help='luz no rosto: 1.2 clareia, 0.8 escurece')
        q.add_argument('--maior', type=int, default=1920, help='lado maior do vídeo final, em pixels')
        q.add_argument('--saida')
        if n == 'foto':
            q.add_argument('--tempo', type=float, default=1., help='segundo do vídeo')
        else:
            q.add_argument('--inicio', type=float, default=0.)
            q.add_argument('--fim', type=float)
    a = p.parse_args()
    if a.o == 'preparar':
        preparar()
        print('Tudo pronto.')
        return
    if not Path(a.arquivo).exists():
        sys.exit(f'Não achei o arquivo {a.arquivo}')
    (fazer_foto if a.o == 'foto' else fazer_video)(a)


if __name__ == '__main__':
    main()
