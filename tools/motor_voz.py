"""Motor de voz em lote (OmniVoice direto, porta 3902) — a GPU gera varias falas numa passada so.

Fala a mesma lingua do /generate do VoiceStudio (multipart: text, language, ref_text, num_step, duration,
denoise, postprocess_output + ref_audio) e devolve WAV 16 bits. Pedidos que chegam juntos (varios dublar.py
em paralelo) viram um lote de ate LOTE falas: medido na RTX 5060, 4 falas em 7,5 s contra 24,7 s uma a uma.
Acabamento igual ao do VoiceStudio: saneamento -> mastering -> preset "broadcast" -> normaliza -2 dBFS (+ marca d'agua se ligada).

Rodar com o python do VoiceStudio (ver pipeline/orquestrador.py, que liga sozinho).
"""
import io, os, sys, json, time, hashlib, unicodedata, threading, queue, tempfile, urllib.request, uuid, collections
from email.parser import BytesParser
from email.policy import default
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler

VS = os.environ.get("DOSSIE_VOICESTUDIO", r"F:\Armazenamento S24\VoiceStudio\project")
sys.path.insert(0, VS); sys.path.insert(0, os.path.join(VS, "backend"))
import numpy as np, soundfile as sf, torch
from omnivoice.models.omnivoice import OmniVoice

LOTE = int(os.environ.get("MOTOR_LOTE", "4"))
ESPERA = 0.25              # s esperando companhia para o lote
OUVIDO = "http://127.0.0.1:3901"

print("carregando OmniVoice…", flush=True)
try:                                   # carga identica a do servidor do VoiceStudio
    import asyncio
    from services.model_manager import get_model
    M = asyncio.run(get_model())
    print("modelo carregado pelo model_manager do VoiceStudio", flush=True)
except Exception as e:
    print("model_manager falhou, carga direta:", e, flush=True)
    M = OmniVoice.from_pretrained("k2-fsa/OmniVoice", device_map="cuda", dtype=torch.float16, load_asr=False)
SR = getattr(M, "sampling_rate", 24000)
try:
    from services.audio_dsp import apply_mastering, normalize_audio, apply_effects_chain, get_effect_chain
    CADEIA = get_effect_chain("broadcast")
except Exception as e:  # sem o backend: so normaliza
    print("sem audio_dsp:", e, flush=True); apply_mastering = None
try:
    from services.watermark import embed_watermark
except Exception:
    embed_watermark = None
try:
    from services.text_normalization import normalize_for_tts
    from services.reference_transcript import strip_script_markup
except Exception as e:
    print("sem normalizacao de texto:", e, flush=True); normalize_for_tts = strip_script_markup = None
print("pronto", flush=True)

try:
    from services.tts_backend import _get_clone_prompt
except Exception as e:
    print("sem _get_clone_prompt:", e, flush=True); _get_clone_prompt = None
TMP = os.path.join(tempfile.gettempdir(), "motor_voz_refs"); os.makedirs(TMP, exist_ok=True)
PROMPTS = collections.OrderedDict()   # cache dos prompts de clonagem (crivo reaproveita a mesma referencia)

def ouvir_en(wav_bytes):
    b = uuid.uuid4().hex
    body = (f'--{b}\r\nContent-Disposition: form-data; name="language"\r\n\r\nen\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="file"; filename="r.wav"\r\nContent-Type: audio/wav\r\n\r\n').encode() + wav_bytes + f"\r\n--{b}--\r\n".encode()
    req = urllib.request.Request(OUVIDO + "/v1/audio/transcriptions", data=body, headers={"Content-Type": f"multipart/form-data; boundary={b}"})
    return json.loads(urllib.request.urlopen(req, timeout=120).read())["text"]

def prompt_de(ref_bytes, ref_text):
    chave = hashlib.sha1(ref_bytes + (ref_text or "").encode()).hexdigest()
    if chave in PROMPTS:
        PROMPTS.move_to_end(chave); return PROMPTS[chave]
    x, sr = sf.read(io.BytesIO(ref_bytes), dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    if not ref_text:                       # referencia longa sem texto: usa os primeiros 15 s e transcreve
        x = x[:int(15 * sr)]
        buf = io.BytesIO(); sf.write(buf, x, sr, format="WAV", subtype="PCM_16"); ref_text = ouvir_en(buf.getvalue())
    p = None
    if _get_clone_prompt:                  # mesma montagem de referencia do VoiceStudio (por arquivo)
        tmp = os.path.join(TMP, chave + ".wav")
        if not os.path.exists(tmp): sf.write(tmp, x, sr, subtype="PCM_16")
        try: p = _get_clone_prompt(M, tmp, ref_text, True, store=False)
        except Exception as e: print("prompt VS falhou:", e, flush=True)
    if p is None:
        p = M.create_voice_clone_prompt((torch.from_numpy(x).unsqueeze(0), sr), ref_text)
    PROMPTS[chave] = p
    if len(PROMPTS) > 256: PROMPTS.popitem(last=False)
    return p

def acabamento(a):
    a = a.float().cpu()
    if a.dim() == 1: a = a.unsqueeze(0)
    a = torch.nan_to_num(a, nan=0.0, posinf=0.0, neginf=0.0)
    if apply_mastering:
        a = apply_mastering(a, sample_rate=SR)
        if CADEIA: a = apply_effects_chain(a, sample_rate=SR, chain=CADEIA)
        a = normalize_audio(a, target_dBFS=-2.0)
    if embed_watermark:
        try: a = embed_watermark(a, SR)
        except Exception: pass
    buf = io.BytesIO(); sf.write(buf, a.squeeze(0).numpy(), SR, format="WAV", subtype="PCM_16")
    return buf.getvalue()

FILA = queue.Queue()

def trabalhador():
    while True:
        prim = FILA.get(); lote = [prim]; fim = time.time() + ESPERA
        chave = (prim["num_step"], prim["denoise"], prim["post"])
        sozinho = prim.get("ref") is None or bool(prim.get("instruct"))   # voz desenhada / sem referencia: fora do lote
        sobra = []
        while not sozinho and len(lote) < LOTE and time.time() < fim:
            try: p = FILA.get(timeout=max(0.01, fim - time.time()))
            except queue.Empty: break
            igual = (p["num_step"], p["denoise"], p["post"]) == chave and p.get("ref") is not None and not p.get("instruct")
            (lote if igual else sobra).append(p)
        for p in sobra: FILA.put(p)
        try:
            prompts = [prompt_de(p["ref"], p["ref_text"]) if p.get("ref") is not None else None for p in lote]
            comum = dict(num_step=chave[0], denoise=chave[1], postprocess_output=chave[2], guidance_scale=2.0, preprocess_prompt=True)
            with torch.inference_mode():
                if len(lote) == 1:   # exatamente a chamada do /generate (valores simples, speed=1.0)
                    p = lote[0]
                    outs = M.generate(text=p["text"], language=p["lang"], voice_clone_prompt=prompts[0], duration=p["dur"],
                                      speed=1.0, instruct=p.get("instruct") or None, **comum)
                else:
                    outs = M.generate(text=[p["text"] for p in lote], language=[p["lang"] for p in lote],
                                      voice_clone_prompt=prompts, duration=[p["dur"] for p in lote],
                                      speed=[1.0] * len(lote), instruct=[None] * len(lote), **comum)
            for p, o in zip(lote, outs): p["res"] = acabamento(o)
        except Exception as e:
            for p in lote: p["erro"] = repr(e)
            torch.cuda.empty_cache()
        for p in lote: p["ok"].set()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def _resp(self, code, b, tipo):
        self.send_response(code); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self._resp(200, json.dumps({"status": "ok", "engine": "omnivoice-lote", "lote": LOTE, "fila": FILA.qsize()}).encode(), "application/json")
    def do_POST(self):
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        msg = BytesParser(policy=default).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + corpo)
        f = {}
        for part in msg.iter_parts():
            n = part.get_param("name", header="content-disposition")
            raw = part.get_payload(decode=True)
            f[n] = raw if n == "ref_audio" else raw.decode("utf-8").strip()   # utf-8 explicito: acentos intactos
        dur = f.get("duration"); lang = f.get("language") or None
        texto = unicodedata.normalize("NFC", f["text"]); ref_text = f.get("ref_text") or None
        if normalize_for_tts: texto = normalize_for_tts(texto, lang)          # mesmo pre-processamento do /generate
        if strip_script_markup and ref_text: ref_text = strip_script_markup(ref_text) or None
        p = dict(text=texto, lang=lang, ref=f.get("ref_audio"), ref_text=ref_text, instruct=f.get("instruct") or None,
                 dur=float(dur) if dur else None, num_step=int(f.get("num_step", 32)),
                 denoise=f.get("denoise", "true") == "true", post=f.get("postprocess_output", "true") == "true", ok=threading.Event())
        FILA.put(p); p["ok"].wait()
        if "erro" in p: self._resp(500, p["erro"].encode(), "text/plain")
        else: self._resp(200, p["res"], "audio/wav")

if __name__ == "__main__":
    threading.Thread(target=trabalhador, daemon=True).start()
    ThreadingHTTPServer(("127.0.0.1", 3902), H).serve_forever()
