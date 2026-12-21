import sys, threading, time, uuid
from pathlib import Path
from types import SimpleNamespace
from docx.oxml.ns import qn
from docx.text.paragraph import Paragraph
from docx import Document
from flask import Flask, jsonify, render_template, request, send_file
from playwright.sync_api import sync_playwright
import auto_zerogpt as z

def _no_input(*_):
    raise RuntimeError("Hasil tidak muncul (timeout)")
z.input = _no_input  # web tidak bisa tekan ENTER

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024
DIR = Path(__file__).parent / "hasil"
DIR.mkdir(exist_ok=True)
jobs, busy = {}, threading.Lock()
SEMBUNYI = True  # False = jendela Chrome ditampilkan

def semua_paragraf(doc):
    """Semua paragraf sesuai urutan, termasuk isi tabel dan kotak teks."""
    hasil = []
    for el in doc.element.body.iter(qn("w:p")):
        if any(a.tag.endswith("}Fallback") for a in el.iterancestors()):
            continue  # salinan ganda kotak teks
        hasil.append(Paragraph(el, doc._body))
    return hasil

def potong_pas(paragraf):
    """Potong pas 15.000 karakter per bagian; bagian terakhir sisanya."""
    teks = "\n".join(p.text for p in paragraf if p.text.strip())
    return [teks[i:i + z.MAX_CHARS] for i in range(0, len(teks), z.MAX_CHARS)]

def run(job, src, out):
    try:
        doc = Document(src)
        paragraf = semua_paragraf(doc)
        chunks = potong_pas(paragraf)
        if not chunks:
            raise ValueError("Dokumen tidak punya teks.")
        job["total"] = len(chunks)
        marks, scores = [], []
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False, args=["--window-position=-32000,-32000",
                "--disable-backgrounding-occluded-windows",
                "--disable-renderer-backgrounding"] if SEMBUNYI else [])
            page = browser.new_page(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")
            for i, chunk in enumerate(chunks, 1):
                part = {"no": i, "chars": len(chunk), "pct": None, "error": ""}
                try:
                    found, text = z.check_zerogpt_chunk(page, chunk)
                    if "tidak terbaca" in text:  # jangan dihitung 0%
                        raise RuntimeError("Skor tidak terbaca")
                    part["pct"] = z.parse_score_percentage(text)
                    marks += found
                    scores.append((len(chunk), part["pct"]))
                except Exception as e:
                    part["error"] = str(e).splitlines()[0]
                job["parts"].append(part)
                if i < len(chunks):
                    time.sleep(z.DELAY_SECONDS)
            browser.close()
        if not scores:
            raise RuntimeError("Semua bagian gagal dicek.")
        job["overall"] = sum(n * s for n, s in scores) / sum(n for n, _ in scores)
        z.highlight_sentences_in_doc(SimpleNamespace(paragraphs=paragraf), marks)
        doc.save(out)
        job["preview"] = [[[r.text, r.font.highlight_color is not None] for r in p.runs]
                          for p in paragraf if p.text.strip()]
        job["state"] = "selesai"
    except Exception as e:
        job.update(state="gagal", error=str(e).splitlines()[0])
    finally:
        busy.release()

@app.get("/")
def index():
    return render_template("index.html")

@app.post("/cek")
def cek():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".docx"):
        return jsonify(error="Pilih file .docx"), 400
    if not busy.acquire(blocking=False):
        return jsonify(error="Masih ada pengecekan berjalan."), 409
    jid = uuid.uuid4().hex
    src = DIR / f"{jid}.docx"
    f.save(src)
    name = Path(f.filename.replace("\\", "/")).stem
    jobs[jid] = {"state": "jalan", "total": 0, "parts": [], "name": name}
    threading.Thread(target=run, args=(jobs[jid], src, DIR / f"{jid}_cek.docx"), daemon=True).start()
    return jsonify(id=jid)

@app.get("/status/<jid>")
def status(jid):
    job = jobs.get(jid)
    return jsonify(job) if job else (jsonify(error="Tidak ditemukan"), 404)

@app.get("/unduh/<jid>")
def unduh(jid):
    job = jobs.get(jid)
    if not job or job["state"] != "selesai":
        return "Belum siap", 404
    return send_file(DIR / f"{jid}_cek.docx", as_attachment=True,
                     download_name=f"{job['name']}_cek.docx")

if __name__ == "__main__":
    # tambah --hp supaya bisa dibuka dari HP (satu WiFi)
    app.run(host="0.0.0.0" if "--hp" in sys.argv else "127.0.0.1", port=5000)
