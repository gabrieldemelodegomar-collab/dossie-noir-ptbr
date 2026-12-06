"""Dossie Noir - Central de Dublagem (orquestrador + painel).

Esteira por lote (um caso, ou um bloco de falas gerais):
  1 Extrair (CPU)      falas em ingles saem do .big.pc            -> audio_orig/<lote>
  2 Mapear  (ouvido)   nome truncado -> chave da legenda (ASR so quando ambiguo); falas sem legenda -> ASR
  3 Traduzir (Claude)  so as falas sem legenda (pipeline/traduzir/<lote>.json -> <lote>_pt.json)
  4 Voz     (GPU)      dublar.py --rapido   (1 variante por fala)
  5 Crivo   (GPU)      dublar.py            (ouve cada fala; regera so as que erraram; ajusta pausas)
  6 Instalar           audiopack.py por arquivo do jogo (so com o jogo fechado)
As faixas rodam ao mesmo tempo: enquanto a GPU dubla o lote N, o ouvido mapeia o N+1 e a CPU extrai os seguintes.

Uso: pythonw orquestrador.py        painel em http://127.0.0.1:8765
"""
import json, os, re, sys, time, threading, subprocess, traceback, collections
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

AQUI = Path(__file__).resolve().parent; ROOT = AQUI.parent; TOOLS = ROOT / 'tools'
sys.path.insert(0, str(TOOLS))
import extrair_audio

PY = os.environ.get("DOSSIE_PYTHON", sys.executable)
PORTA = 8765
ESTADO_P = AQUI / 'estado.json'; LOGS = AQUI / 'logs'; TRAD = AQUI / 'traduzir'
LOGS.mkdir(exist_ok=True); TRAD.mkdir(exist_ok=True)
SEM_JANELA = 0x08000000
ETAPAS = ['extrair', 'mapear', 'traduzir', 'voz', 'crivo']

def nome_caso(cod, textos):
    return textos.get(cod.upper() + '_CASE_NAME', '')

# ---------------------------------------------------------------- plano
MESAS = ['Patrulha', 'Flashbacks', 'Trânsito', 'Homicídios', 'Narcóticos', 'Incêndios', 'Crimes de rua',
         'Falas gerais', 'Pedestres e NPCs']
DLC_DE = {'dlc.dlc1.big.pc': 'at004', 'dlc.dlc2.big.pc': 'aa005', 'dlc.dlc3.big.pc': 'av004',
          'dlc.dlc4.big.pc': 'av002', 'dlc.dlc9.big.pc': 'at002'}
PARCEIRO = {'bekowsky': ('Trânsito', 'Falas do parceiro Bekowsky'), 'galloway': ('Homicídios', 'Falas do parceiro Galloway'),
            'earle': ('Narcóticos', 'Falas do parceiro Earle'), 'biggs': ('Incêndios', 'Falas do parceiro Biggs'),
            'kelso': ('Incêndios', 'Falas de Jack Kelso'), 'patrolmandunn': ('Patrulha', 'Falas do parceiro Dunn'),
            'phelps': ('Falas gerais', 'Falas gerais do Phelps')}
MESA_LETRA = {'pt': 'Patrulha', 'np': 'Flashbacks', 'at': 'Trânsito', 'ah': 'Homicídios', 'av': 'Narcóticos', 'aa': 'Incêndios'}

def montar_plano(inv, textos):
    lotes = {}
    def add(lid, arq, mesa, titulo, it, pasta=None):
        l = lotes.setdefault(lid, dict(id=lid, arq=arq, mesa=mesa, titulo=titulo, pasta=pasta or lid, hashes=[]))
        l['hashes'].append(it['hash'])
    for arq, its in inv.items():
        for it in its:
            n = it['name']; pre = n.split('_')[0]
            if arq == 'da.big.pc':
                continue
            if pre == 'global':
                fal = n.split('_')[1]
                if arq.startswith('dlc.'):
                    caso = DLC_DE[arq]
                    add(f'global_{caso}', arq, MESA_LETRA[caso[:2]], f'Falas gerais de "{nome_caso(caso, textos)}"', it)
                elif fal in PARCEIRO:
                    m, t = PARCEIRO[fal]
                    add('dunn_global' if fal == 'patrolmandunn' else f'global_{fal}', arq, m, t, it)
                else:
                    add('global_outros', arq, 'Falas gerais', 'Falas gerais de outros personagens', it)
                continue
            if not re.fullmatch(r'[a-z]+\d{3}', pre):
                continue                                   # sons numerados (sem fala)
            if arq.startswith('dlc.') and pre != DLC_DE[arq]:
                continue                                   # 1 ou 2 falas soltas repetidas do jogo base
            if pre in ('pt006', 'np001', 'pt001'):
                add('pt006', arq, 'Patrulha', 'Reflexo (caso 1)', it); continue
            lid = pre if arq == 'cases_1_1.big.pc' else pre + '_dlc'
            if pre[:2] in MESA_LETRA:
                mesa = MESA_LETRA[pre[:2]]
                tit = nome_caso(pre, textos) or (f'Flashback {pre[2:]}' if pre.startswith('np') else pre.upper())
                if arq.startswith('dlc.'): tit += ' (DLC)'
                elif pre in DLC_DE.values(): tit += ' (parte no jogo base)'
            else:
                mesa, tit = 'Crimes de rua', f'Crime de rua {pre.upper()}'
            add(lid, arq, mesa, tit, it)
    # pedestres / NPCs (da.big.pc): blocos de ~400 falas agrupados por personagem
    da = sorted(inv.get('da.big.pc', []), key=lambda i: i['name'])
    for k in range(0, len(da), 400):
        bloco = da[k:k + 400]; lid = f'npc_{k // 400 + 1:02d}'
        for it in bloco: add(lid, 'da.big.pc', 'Pedestres e NPCs', f'Pedestres e NPCs — bloco {k // 400 + 1}', it)
    def ordem(l):
        i = l['id']; m = MESAS.index(l['mesa'])
        glob = 0 if i.startswith('global_') and not i.endswith(('phelps', 'outros')) else 1
        num = re.search(r'(\d+)', i); num = int(num.group(1)) if num else 0
        pri = {'pt006': 0, 'pt007': 1, 'pt008': 2, 'pt003': 3, 'pt005': 4, 'pt002': 5}.get(i, 9)
        return (m, pri, glob, num, i)
    lista = sorted(lotes.values(), key=ordem)
    for l in lista: l['total'] = len(l['hashes'])
    return lista

# ---------------------------------------------------------------- estado
TRAVA = threading.RLock()
E = {}

def salvar():
    with TRAVA:
        tmp = ESTADO_P.with_suffix('.tmp'); tmp.write_text(json.dumps(E, ensure_ascii=False, indent=1), encoding='utf-8')
        os.replace(tmp, ESTADO_P)

def evento(txt, tipo='info'):
    with TRAVA:
        E['eventos'].insert(0, dict(t=time.time(), txt=txt, tipo=tipo)); del E['eventos'][80:]
    salvar()

def ler_json(p, padrao):
    try: return json.loads(Path(p).read_text(encoding='utf-8'))
    except Exception: return padrao

_textos = {'m': 0, 'd': {}}
def textos():
    p = ROOT / 'textos_dublagem.json'
    if not p.is_file():
        raise SystemExit("Importe os dados locais: falta textos_dublagem.json na raiz do projeto.")
    m = p.stat().st_mtime
    if m != _textos['m']: _textos.update(m=m, d=ler_json(p, {}))
    return _textos['d']

_en = {'m': None, 'd': {}}
def textos_en():
    m = tuple(sorted((f.name, f.stat().st_mtime) for f in (ROOT / 'fonte').glob('*.json')))
    if m != _en['m']:
        import mapear_asr
        _en.update(m=m, d=mapear_asr.textos_en())
    return _en['d']

def iniciar_estado():
    global E
    inv_p = AQUI / 'inventario.json'
    traducoes = textos()
    if not inv_p.exists():
        inv = {a: extrair_audio.inventario(a) for a in ['cases_1_1.big.pc', 'dlc.dlc1.big.pc', 'dlc.dlc2.big.pc',
               'dlc.dlc3.big.pc', 'dlc.dlc4.big.pc', 'dlc.dlc9.big.pc', 'da.big.pc']}
        inv_p.write_text(json.dumps(inv), encoding='utf-8')
    inv = json.loads(inv_p.read_text(encoding='utf-8'))
    plano = montar_plano(inv, traducoes)
    velho = ler_json(ESTADO_P, {})
    E = dict(inicio=velho.get('inicio', time.time()), pausado=velho.get('pausado', True),
             pausar_no_jogo=velho.get('pausar_no_jogo', False), eventos=velho.get('eventos', []),
             historico=velho.get('historico', []), instalacao=velho.get('instalacao', {}), lotes=[])
    for inf in E['instalacao'].values():   # instalacao cortada no meio (central caiu): refaz assim que puder
        if inf.get('status') == 'rodando':
            inf.update(status='interrompida', sujo=True, pedido=True)
    vl = {l['id']: l for l in velho.get('lotes', [])}
    for l in plano:
        o = vl.get(l['id'], {})
        et = o.get('etapas') or {k: dict(status='pendente', feito=0, total=0) for k in ETAPAS}
        for k in ETAPAS:
            et.setdefault(k, dict(status='pendente', feito=0, total=0))
            if et[k]['status'] == 'rodando': et[k]['status'] = 'pendente'
        if l['id'] in ('pt006', 'dunn_global') and not o and any((ROOT / 'dub' / l['pasta']).glob('*.wav')):
            for k in ETAPAS: et[k] = dict(status='ok', feito=0, total=0)
        E['lotes'].append(dict(l, etapas=et, dubladas=o.get('dubladas', 0), conferidas=o.get('conferidas', 0),
                               elegiveis=o.get('elegiveis', 0), sem_texto=o.get('sem_texto', 0), instalado=o.get('instalado', 0)))
    for l in E['lotes']:
        try: medir(l)
        except Exception: traceback.print_exc()
    salvar()

def lote(lid):
    return next(l for l in E['lotes'] if l['id'] == lid)

# ---------------------------------------------------------------- medicao
def jogo_aberto():
    try:
        r = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq LANoire.exe', '/NH'], capture_output=True, text=True, errors='ignore', creationflags=SEM_JANELA)
        return 'LANoire.exe' in r.stdout
    except Exception: return False

_ch = {}
def chaves(orig, idx, pt):
    """Chave de cada fala como o dublar.py resolve (key do index ou nome truncado), com cache por versao do index."""
    import dublar
    m = ((orig / 'index.json').stat().st_mtime, _textos['m'])
    if _ch.get(str(orig), (None,))[0] != m:
        lk = list(pt); _ch[str(orig)] = (m, [it.get('key') or dublar.chave_completa(it['name'], lk) for it in idx])
    return _ch[str(orig)][1]

def medir(l):
    """Conta no disco: dubladas, conferidas e elegiveis (falas com texto PT e ingles)."""
    orig = ROOT / 'audio_orig' / l['pasta']; dub = ROOT / 'dub' / l['pasta']
    idx = ler_json(orig / 'index.json', [])
    if not idx: return
    pt = textos(); en = textos_en(); rep = ler_json(dub / 'relatorio.json', {})
    ch = chaves(orig, idx, pt)
    eleg = [k for k in ch if k in pt and pt[k].strip() and en.get(k, '').strip()]
    l['elegiveis'] = len(eleg)
    l['dubladas'] = sum(1 for it in idx if (dub / (it['file'][:-4] + '.wav')).exists())
    l['conferidas'] = sum(1 for it in idx if (rep.get(it['file'], {}).get('escolhida') or {}).get('acerto') is not None)
    l['sem_texto'] = sum(1 for k in ch if not k)
    et = l['etapas']
    if et['mapear']['status'] == 'rodando':
        et['mapear'].update(feito=sum(1 for it in idx if it.get('key') or it.get('ouviu_en') or it.get('sem_par')), total=len(idx))
    if et['voz']['status'] in ('rodando', 'ok'): et['voz'].update(feito=l['dubladas'], total=l['elegiveis'])
    if et['crivo']['status'] in ('rodando', 'ok'): et['crivo'].update(feito=l['conferidas'], total=l['elegiveis'])

def medidor():
    while True:
        try:
            with TRAVA:
                for l in E['lotes']:
                    if any(l['etapas'][k]['status'] == 'rodando' for k in ('mapear', 'voz', 'crivo')): medir(l)
                tot = sum(l['dubladas'] for l in E['lotes'])
                E['historico'].append([time.time(), tot]); del E['historico'][:-400]
                E['jogo_aberto'] = jogo_aberto()
            salvar()
        except Exception:
            traceback.print_exc()
        time.sleep(5)

# ---------------------------------------------------------------- execucao
PROCS = {}

def rodar(faixa, l, etapa, cmd):
    """Roda uma ferramenta; devolve True se terminou bem. Pausar mata o processo (as ferramentas retomam de onde pararam)."""
    log = open(LOGS / f"{l['pasta']}_{etapa}.log", 'a', encoding='utf-8')
    log.write(f'\n=== {time.ctime()} {" ".join(map(str, cmd))}\n'); log.flush()
    p = subprocess.Popen([str(c) for c in cmd], cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, creationflags=SEM_JANELA,
                         env=dict(os.environ, PYTHONIOENCODING='utf-8'))
    PROCS[faixa] = p
    while p.poll() is None:
        if parar_faixa(faixa): p.kill(); p.wait(); PROCS.pop(faixa, None); return None
        time.sleep(1)
    PROCS.pop(faixa, None)
    return p.returncode == 0

def parar_faixa(faixa):
    if E['pausado']: return True
    return (faixa.startswith('gpu') or faixa == 'ouvido') and E['pausar_no_jogo'] and E.get('jogo_aberto')

def marcar(l, etapa, status, **kw):
    with TRAVA:
        l['etapas'][etapa].update(status=status, **kw)
        if status == 'rodando': l['etapas'][etapa]['desde'] = time.time()
    salvar()

def proximo(cond):
    with TRAVA:
        for l in E['lotes']:
            r = cond(l)
            if r: return l, r
    return None, None

def faixa_cpu():
    while True:
        if E['pausado']: time.sleep(2); continue
        l, _ = proximo(lambda l: l['etapas']['extrair']['status'] == 'pendente' and 'x')
        if not l: time.sleep(5); continue
        marcar(l, 'extrair', 'rodando', feito=0, total=l['total'])
        try:
            its = [i for i in json.loads((AQUI / 'inventario.json').read_text(encoding='utf-8'))[l['arq']] if i['hash'] in set(l['hashes'])]
            for n in extrair_audio.extrair(l['arq'], its, str(ROOT / 'audio_orig' / l['pasta'])):
                if n % 20 == 0: l['etapas']['extrair']['feito'] = n
            marcar(l, 'extrair', 'ok', feito=l['total'])
            evento(f"Extraídas {l['total']} falas de {l['titulo']}")
        except Exception as ex:
            marcar(l, 'extrair', 'erro', erro=str(ex)); evento(f"Erro ao extrair {l['titulo']}: {ex}", 'erro')

def faixa_ouvido():
    while True:
        if parar_faixa('ouvido'): time.sleep(2); continue
        l, _ = proximo(lambda l: l['etapas']['extrair']['status'] == 'ok' and l['etapas']['mapear']['status'] == 'pendente' and 'x')
        if not l: time.sleep(5); continue
        pasta = ROOT / 'audio_orig' / l['pasta']
        marcar(l, 'mapear', 'rodando', feito=0, total=l['total'])
        ok = True
        for tool in ('mapear_asr.py', 'resolver_duplicados.py', 'asr_sem_chave.py'):
            r = rodar('ouvido', l, 'mapear', [PY, TOOLS / tool, pasta])
            if r is None: marcar(l, 'mapear', 'pendente'); ok = None; break
            if not r: ok = False; break
        if ok is None: continue
        if not ok:
            marcar(l, 'mapear', 'erro'); evento(f"Erro ao mapear {l['titulo']} (ver pipeline/logs)", 'erro'); continue
        with TRAVA: medir(l)
        marcar(l, 'mapear', 'ok', feito=l['total'], total=l['total'])
        sem = ler_json(pasta / 'sem_legenda.json', {})
        if sem:
            (TRAD / f"{l['pasta']}.json").write_text(json.dumps(sem, indent=1, ensure_ascii=False), encoding='utf-8')
            marcar(l, 'traduzir', 'aguardando', feito=0, total=len(sem))
            evento(f"{l['titulo']}: {len(sem)} falas sem legenda esperando tradução do Claude", 'aviso')
        else:
            marcar(l, 'traduzir', 'ok', feito=0, total=0)
        evento(f"Mapeado {l['titulo']}: {l['elegiveis']} falas com texto")

def aplicar_traducoes():
    """Junta <lote>_pt.json (traduzido pelo Claude) ao textos_dublagem.json e libera a voz dessas falas."""
    while True:
        try:
            for l in list(E['lotes']):
                ptp = TRAD / f"{l['pasta']}_pt.json"
                if l['etapas']['traduzir']['status'] != 'aguardando' or not ptp.exists(): continue
                tr = ler_json(ptp, None)
                if not tr: continue
                orig = ROOT / 'audio_orig' / l['pasta']; idx = ler_json(orig / 'index.json', [])
                fonte = ler_json(ROOT / 'fonte' / f"semleg_{l['pasta']}.json", {}); novos = {}
                for it in idx:
                    pt = tr.get(it['file']) or tr.get(it['hash'])
                    if it.get('key') or not pt or not it.get('ouviu_en'): continue
                    k = f"semleg_{l['pasta']}_{it['hash']}"
                    it['key'] = k; fonte[k] = it['ouviu_en']; novos[k] = pt
                (ROOT / 'fonte' / f"semleg_{l['pasta']}.json").write_text(json.dumps(fonte, indent=1, ensure_ascii=False), encoding='utf-8')
                (orig / 'index.json').write_text(json.dumps(idx, indent=1, ensure_ascii=False), encoding='utf-8')
                p = ROOT / 'textos_dublagem.json'; t = ler_json(p, {}); t.update(novos)
                tmp = p.with_suffix('.tmp'); tmp.write_text(json.dumps(t, indent=1, ensure_ascii=False), encoding='utf-8'); os.replace(tmp, p)
                with TRAVA:
                    marcar(l, 'traduzir', 'ok', feito=len(novos), total=len(tr))
                    for k in ('voz', 'crivo'):
                        if l['etapas'][k]['status'] == 'ok': l['etapas'][k]['status'] = 'pendente'
                    medir(l)
                evento(f"Tradução aplicada: {len(novos)} falas sem legenda de {l['titulo']}")
        except Exception:
            traceback.print_exc()
        time.sleep(10)

VAGAS_GPU = 4   # dublar.py em paralelo -> o motor junta os pedidos em lotes de 4 falas por passada na GPU

def faixa_gpu(vaga=0):
    nome = f'gpu{vaga}'
    while True:
        if parar_faixa(nome): time.sleep(2); continue
        # cada vaga pega o proximo lote livre; dentro do lote, voz -> crivo
        with TRAVA:
            l, etapa = proximo(lambda l: l['etapas']['mapear']['status'] == 'ok' and (
                'crivo' if l['etapas']['voz']['status'] == 'ok' and l['etapas']['crivo']['status'] == 'pendente' else
                'voz' if l['etapas']['voz']['status'] == 'pendente' else None))
            if l:
                if etapa == 'voz' and l['elegiveis'] == 0:
                    l['etapas']['voz']['status'] = l['etapas']['crivo']['status'] = 'ok'; continue
                marcar(l, etapa, 'rodando')       # reserva o lote dentro da trava: duas vagas nunca pegam o mesmo
        if not l: time.sleep(5); continue
        cmd = [PY, TOOLS / 'dublar.py', ROOT / 'audio_orig' / l['pasta'], ROOT / 'textos_dublagem.json', ROOT / 'dub' / l['pasta']]
        if etapa == 'voz': cmd.append('--rapido')
        r = rodar(nome, l, etapa, cmd)
        with TRAVA: medir(l)
        if r is None: marcar(l, etapa, 'pendente'); continue
        if not r: marcar(l, etapa, 'erro'); evento(f"Erro na etapa {etapa} de {l['titulo']} (ver pipeline/logs)", 'erro'); continue
        marcar(l, etapa, 'ok')
        if etapa == 'voz': evento(f"Voz gerada: {l['dubladas']} falas de {l['titulo']}")
        else:
            evento(f"Lote pronto: {l['titulo']} ({l['conferidas']} falas conferidas)", 'ok')
            with TRAVA: E['instalacao'].setdefault(l['arq'], {})['sujo'] = True

def instalar(arq, forcar=False):
    if jogo_aberto():
        evento('Instalação adiada: feche o jogo para instalar', 'aviso'); return False
    prontos = [l for l in E['lotes'] if l['arq'] == arq and l['dubladas'] > 0]
    if not prontos: return False
    E['instalacao'][arq] = dict(status='rodando', desde=time.time())
    evento(f"Instalando {sum(l['dubladas'] for l in prontos)} falas em {arq}…")
    cmd = [PY, TOOLS / 'audiopack.py'] + [ROOT / 'dub' / l['pasta'] for l in prontos] + ['--arq', arq, '--install']
    log = open(LOGS / f'instalar_{arq}.log', 'a', encoding='utf-8')
    r = subprocess.run([str(c) for c in cmd], cwd=str(ROOT), stdout=log, stderr=subprocess.STDOUT, creationflags=SEM_JANELA)
    ok = r.returncode == 0
    with TRAVA:
        E['instalacao'][arq] = dict(status='ok' if ok else 'erro', quando=time.time(), sujo=not ok)
        if ok:
            for l in prontos: l['instalado'] = l['dubladas']
    evento(f"{'Instalado' if ok else 'ERRO ao instalar'}: {arq}", 'ok' if ok else 'erro')
    return ok

def faixa_instalar():
    """Instala sozinho quando uma mesa inteira fica pronta e o jogo esta fechado (ou pelo botao do painel)."""
    while True:
        time.sleep(20)
        try:
            for arq, inf in list(E['instalacao'].items()):
                if not inf.get('sujo') or inf.get('status') == 'rodando': continue
                mesa_pronta = any(all(x['etapas']['crivo']['status'] == 'ok' for x in E['lotes'] if x['mesa'] == m)
                                  for m in {l['mesa'] for l in E['lotes'] if l['arq'] == arq})
                if (mesa_pronta or inf.get('pedido')) and not jogo_aberto() and not E['pausado']:
                    instalar(arq)
        except Exception:
            traceback.print_exc()

# ---------------------------------------------------------------- painel
class Painel(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _env(self, corpo, tipo='application/json'):
        b = corpo.encode('utf-8') if isinstance(corpo, str) else corpo
        self.send_response(200); self.send_header('Content-Type', tipo + '; charset=utf-8')
        self.send_header('Cache-Control', 'no-store'); self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        if self.path.startswith('/estado'):
            with TRAVA:
                s = dict(E); s['lotes'] = [{k: v for k, v in l.items() if k != 'hashes'} for l in E['lotes']]
                s['agora'] = time.time(); s['mesas'] = MESAS
                s['faixas'] = {f: True for f in PROCS}
                self._env(json.dumps(s, ensure_ascii=False))
        else:
            self._env((AQUI / 'painel.html').read_text(encoding='utf-8'), 'text/html')
    def do_POST(self):
        acao = self.path.strip('/').split('/')[-1]
        with TRAVA:
            if acao == 'pausar': E['pausado'] = True; evento('Esteira pausada')
            elif acao == 'retomar': E['pausado'] = False; evento('Esteira em andamento', 'ok')
            elif acao == 'jogo': E['pausar_no_jogo'] = not E['pausar_no_jogo']; evento('Pausar GPU com o jogo aberto: ' + ('sim' if E['pausar_no_jogo'] else 'não'))
            elif acao == 'instalar':
                for arq in {l['arq'] for l in E['lotes'] if l['dubladas'] > l['instalado']}:
                    E['instalacao'].setdefault(arq, {}).update(sujo=True, pedido=True)
                evento('Instalação pedida (roda quando o jogo estiver fechado)')
            elif acao == 'refazer':                   # reabre etapas com erro
                for l in E['lotes']:
                    for k in ETAPAS:
                        if l['etapas'][k]['status'] == 'erro': l['etapas'][k]['status'] = 'pendente'
                evento('Etapas com erro voltaram para a fila')
        salvar(); self._env('{"ok":true}')

VS_ROOT = Path(os.environ.get("DOSSIE_VOICESTUDIO", r"F:\Armazenamento S24\VoiceStudio\project"))
VS_PY = os.environ.get("DOSSIE_VS_PYTHON", str(VS_ROOT / ".venv" / "Scripts" / "python.exe"))

def garantir_ouvido():
    """Mantem o ouvido local (Parakeet na CPU, todos os nucleos) ligado: a GPU fica so para a voz."""
    import urllib.request
    nucleos = os.cpu_count() or 8
    while True:
        try:
            urllib.request.urlopen('http://127.0.0.1:3901', timeout=3)
        except Exception:
            env = dict(os.environ, OUVIDO_COPIAS='4', OUVIDO_THREADS=str(max(2, nucleos // 4)))
            subprocess.Popen([VS_PY, str(TOOLS / 'ouvido.py')], cwd=str(TOOLS), env=env, creationflags=SEM_JANELA,
                             stdout=open(LOGS / 'ouvido.log', 'a'), stderr=subprocess.STDOUT)
            evento(f'Ouvido local ligado (CPU, {nucleos} núcleos)')
            time.sleep(60)
        time.sleep(15)

def garantir_motor():
    """Mantem o motor de voz em lote (porta 3902) ligado. Ele carrega o modelo pelo proprio VoiceStudio,
    entao o servidor do VoiceStudio (3900) fica desligado enquanto a esteira roda (os dois nao cabem nos 8 GB)."""
    import urllib.request
    while True:
        try:
            urllib.request.urlopen('http://127.0.0.1:3902', timeout=3)
        except Exception:
            env = dict(os.environ, MOTOR_LOTE='4')
            subprocess.Popen([VS_PY, str(TOOLS / 'motor_voz.py')], cwd=str(VS_ROOT / "backend"), env=env,
                             creationflags=SEM_JANELA, stdout=open(LOGS / 'motor.log', 'a'), stderr=subprocess.STDOUT)
            evento('Motor de voz em lote ligado (4 falas por passada na GPU)')
            time.sleep(90)
        time.sleep(15)

def main():
    iniciar_estado()
    alvos = [garantir_ouvido, garantir_motor, medidor, faixa_cpu, faixa_ouvido, aplicar_traducoes, faixa_instalar]
    alvos += [(lambda v=v: faixa_gpu(v)) for v in range(VAGAS_GPU)]
    for alvo in alvos:
        threading.Thread(target=alvo, daemon=True).start()
    evento('Central de dublagem ligada' + (' (pausada)' if E['pausado'] else ''))
    ThreadingHTTPServer(('127.0.0.1', PORTA), Painel).serve_forever()

if __name__ == '__main__':
    sys.stdout = sys.stdout or open(LOGS / 'orquestrador.log', 'a', encoding='utf-8')
    sys.stderr = sys.stderr or sys.stdout
    main()
