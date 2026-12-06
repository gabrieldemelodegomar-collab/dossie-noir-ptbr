"""Ouvido local: reconhecimento de fala rapido (Parakeet TDT 0.6B v3 int8, sherpa-onnx, CPU) na porta 3901.
Mesma rota do VoiceStudio (/v1/audio/transcriptions) -> o dublar.py manda a escuta pra ca e a GPU fica so gerando voz.
Rodar com o python do VoiceStudio (tem sherpa_onnx e soundfile):
  "F:\\Armazenamento S24\\VoiceStudio\\project\\.venv\\Scripts\\python.exe" ouvido.py
"""
import json, io, glob, os, threading
from email.parser import BytesParser
from email.policy import default
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
import numpy as np, soundfile as sf, sherpa_onnx

M = os.environ.get("DOSSIE_PARAKEET")
if not M:
    snapshots = sorted(glob.glob(r"F:\Producao-Reels\VoiceStudio\modelos\models--csukuangfj--sherpa-onnx-nemo-parakeet-tdt-0.6b-v3-int8\snapshots\*"))
    if not snapshots:
        raise SystemExit("Configure DOSSIE_PARAKEET com a pasta do snapshot Parakeet.")
    M = snapshots[-1]
N = int(os.environ.get("OUVIDO_THREADS", "4"))
RECS = [sherpa_onnx.OfflineRecognizer.from_transducer(
    encoder=os.path.join(M, "encoder.int8.onnx"), decoder=os.path.join(M, "decoder.int8.onnx"),
    joiner=os.path.join(M, "joiner.int8.onnx"), tokens=os.path.join(M, "tokens.txt"),
    model_type="nemo_transducer", num_threads=N) for _ in range(int(os.environ.get("OUVIDO_COPIAS", "3")))]
LIVRES = list(RECS); TRAVA = threading.Condition()

def transcrever(dados):
    x, sr = sf.read(io.BytesIO(dados), dtype="float32")
    if x.ndim > 1: x = x.mean(1)
    with TRAVA:
        while not LIVRES: TRAVA.wait()
        rec = LIVRES.pop()
    try:
        s = rec.create_stream(); s.accept_waveform(sr, x); rec.decode_stream(s)
        return s.result.text.strip()
    finally:
        with TRAVA: LIVRES.append(rec); TRAVA.notify()

class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        b = b'{"status":"ok","engine":"parakeet-tdt-0.6b-v3"}'
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)
    def do_POST(self):
        corpo = self.rfile.read(int(self.headers["Content-Length"]))
        msg = BytesParser(policy=default).parsebytes(b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + corpo)
        dados = next(p.get_payload(decode=True) for p in msg.iter_parts() if p.get_param("name", header="content-disposition") == "file")
        b = json.dumps({"text": transcrever(dados)}, ensure_ascii=False).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

if __name__ == "__main__":
    ThreadingHTTPServer(("127.0.0.1", 3901), H).serve_forever()
