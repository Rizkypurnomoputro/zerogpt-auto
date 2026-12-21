import time
import re
from docx import Document
from docx.enum.text import WD_COLOR_INDEX
from playwright.sync_api import sync_playwright

# --- KONFIGURASI ---
INPUT_FILE = "input3.docx"
OUTPUT_FILE = "output3.docx"
MAX_CHARS = 15000                      # Batas mutlak maksimal 15.000 karakter
MIN_CHARS = int(MAX_CHARS * 0.997)     # Toleransi kurang maks 0,3% (14.955 karakter)
DELAY_SECONDS = 8                      # Jeda antar request agar tidak kena rate-limit


def smart_chunk_text(paragraphs, max_chars=MAX_CHARS, min_chars=MIN_CHARS):
    """Memotong teks menjadi chunk berukuran 14.955–15.000 karakter (kecuali chunk terakhir)."""
    full_text = "\n".join(p.text for p in paragraphs if p.text.strip())
    chunks = []
    start = 0
    total_len = len(full_text)

    while start < total_len:
        end = start + max_chars
        if end >= total_len:
            chunks.append(full_text[start:].strip())
            break

        slice_text = full_text[start:end]

        # Prioritas 1: Cari akhir kalimat (. ! ? atau baris baru) di rentang 14.955–15.000
        last_break = max(
            slice_text.rfind(". "),
            slice_text.rfind(".\n"),
            slice_text.rfind("! "),
            slice_text.rfind("? "),
            slice_text.rfind("\n"),
        )

        if last_break >= min_chars - 1:
            end = start + last_break + 1
        else:
            # Prioritas 2: Jika tidak ada akhir kalimat di rentang 0,3%, cari spasi terakhir
            last_space = slice_text.rfind(" ")
            if last_space >= min_chars:
                end = start + last_space
            else:
                # Prioritas 3 (fallback mutlak): potong tepat di batas 15.000 karakter
                end = start + max_chars

        chunk = full_text[start:end].strip()
        if len(chunk) > max_chars:
            chunk = chunk[:max_chars]

        chunks.append(chunk)
        start = end

    return [c for c in chunks if c]


def check_zerogpt_chunk(page, text):
    """Mengirim chunk ke ZeroGPT, menunggu hasil selesai dirender, lalu mengambil semua tag <mark>."""
    page.goto("https://www.zerogpt.com/", wait_until="domcontentloaded", timeout=60000)

    textarea = page.locator("textarea#textArea")
    textarea.wait_for(state="visible", timeout=20000)
    textarea.fill(text)

    detect_btn = page.locator("button.scoreButton")
    detect_btn.click()

    # Tunggu hingga tag <mark> atau teks persentase "% AI GPT" muncul
    try:
        page.wait_for_function(
            """() => {
                const hasMark = document.querySelectorAll('mark').length > 0;
                const hasScore = /\\d+(\\.\\d+)?%\\s*AI\\s*GPT/i.test(document.body.innerText);
                return hasMark || hasScore;
            }""",
            timeout=45000
        )
    except Exception:
        print("  [!] Timeout menunggu hasil. Cek apakah ada CAPTCHA di browser.")
        input("  [>] Selesaikan CAPTCHA (jika ada) & tunggu hasil muncul, lalu tekan ENTER...")

    # Beri jeda 2 detik agar semua tag <mark> selesai dirender penuh
    time.sleep(2)

    # Ambil semua isi teks dari tag <mark>
    highlighted_texts = page.evaluate("""() => {
        return Array.from(document.querySelectorAll('mark'))
            .map(el => (el.innerText || '').trim())
            .filter(t => t.length > 5);
    }""")

    # Ambil skor persentase AI dari teks halaman
    score_text = page.evaluate("""() => {
        const match = document.body.innerText.match(/\\d+(\\.\\d+)?%\\s*AI\\s*GPT\\*?/i);
        return match ? match[0] : '0% / Skor tidak terbaca';
    }""")

    return highlighted_texts, score_text


def parse_score_percentage(score_text):
    """Mengambil angka persentase dari teks skor ZeroGPT, misal '65.4% AI GPT' -> 65.4."""
    match = re.search(r"(\d+(?:\.\d+)?)\s*%", score_text)
    return float(match.group(1)) if match else None


def highlight_sentences_in_doc(doc, ai_sentences):
    """Mencari kalimat AI di dalam dokumen Word dan memberi highlight kuning."""
    cleaned_targets = set()
    for s in ai_sentences:
        norm = re.sub(r"\s+", " ", s).strip()
        if len(norm) > 10:
            cleaned_targets.add(norm)

    hit_count = 0
    for para in doc.paragraphs:
        if not para.text.strip():
            continue
        para_norm = re.sub(r"\s+", " ", para.text)

        for target in cleaned_targets:
            snippet = target[:40]
            if target in para_norm or snippet in para_norm:
                matched_run = False
                for run in para.runs:
                    if run.text.strip() and (
                        run.text.strip() in target or target in run.text
                    ):
                        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
                        matched_run = True
                        hit_count += 1
                if not matched_run:
                    for run in para.runs:
                        run.font.highlight_color = WD_COLOR_INDEX.YELLOW
                    hit_count += 1
                break

    return hit_count


def main():
    print(f"Membaca file: {INPUT_FILE} ...")
    doc = Document(INPUT_FILE)
    chunks = smart_chunk_text(doc.paragraphs, MAX_CHARS, MIN_CHARS)
    print(f"Total teks dipecah menjadi {len(chunks)} bagian (rentang {MIN_CHARS}–{MAX_CHARS} karakter/bagian).\n")

    all_ai_sentences = []
    chunk_results = []  # Menyimpan (panjang_karakter, skor_persen)

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        )
        page = context.new_page()

        for i, chunk in enumerate(chunks, start=1):
            print(f"[{i}/{len(chunks)}] Mengirim {len(chunk)} karakter ke ZeroGPT...")
            try:
                highlights, score = check_zerogpt_chunk(page, chunk)
                print(f"  -> Hasil: {score}")
                print(f"  -> Ditemukan {len(highlights)} potongan kalimat yang di-highlight.")
                all_ai_sentences.extend(highlights)

                pct = parse_score_percentage(score)
                if pct is not None:
                    chunk_results.append((len(chunk), pct))
            except Exception as e:
                print(f"  [!] Gagal memproses bagian {i}: {e}")

            if i < len(chunks):
                print(f"  -> Menunggu {DELAY_SECONDS} detik sebelum bagian berikutnya...\n")
                time.sleep(DELAY_SECONDS)

        browser.close()

    # Tampilkan rincian per part & persentase overall AI di terminal
    print("\n=== RINGKASAN SKOR AI ===")
    if chunk_results:
        total_chars = sum(length for length, _ in chunk_results)
        weighted_sum = sum(length * pct for length, pct in chunk_results)
        overall_weighted = weighted_sum / total_chars
        overall_simple = sum(pct for _, pct in chunk_results) / len(chunk_results)

        low_val = min(overall_simple, overall_weighted)
        high_val = max(overall_simple, overall_weighted)

        for idx, (length, pct) in enumerate(chunk_results, start=1):
            print(f"Part {idx} ({length:,} karakter) : {pct:.2f}%")

        print("-" * 40)
        print(f"Bagian berhasil terbaca : {len(chunk_results)}/{len(chunks)}")
        print(f"Total karakter tercek   : {total_chars:,} karakter")
        print(f"Overall AI (tertimbang) : {overall_weighted:.2f}%")
        print(f"Overall AI (rata-rata)  : {overall_simple:.2f}%")
        print(f"Overall AI (rentang)    : {low_val:.2f}% - {high_val:.2f}%")
    else:
        print("Tidak ada skor persentase yang berhasil terbaca.")

    print("\nMenerapkan highlight kuning ke dokumen Word...")
    total_hits = highlight_sentences_in_doc(doc, all_ai_sentences)
    doc.save(OUTPUT_FILE)
    print(f"Selesai! {total_hits} bagian ditandai. File disimpan sebagai: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()