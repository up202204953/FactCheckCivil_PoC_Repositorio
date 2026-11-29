"""Extração local, sem OCR nem escrita dos documentos em disco."""
import hashlib
import pymupdf

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 10
MAX_CHARS = 6500  # salvaguarda conservadora, não equivale a contagem de tokens


def extrair_pdf(raw: bytes) -> dict:
    if not raw or len(raw) > MAX_BYTES:
        raise ValueError('O PDF deve ter entre 1 byte e 10 MB.')
    if not raw.startswith(b'%PDF-'):
        raise ValueError('O ficheiro não apresenta um cabeçalho PDF válido.')
    try:
        doc = pymupdf.open(stream=raw, filetype='pdf')
    except Exception as exc:
        raise ValueError('Não foi possível abrir este PDF.') from exc
    with doc:
        if doc.needs_pass:
            raise ValueError('PDF protegido por palavra-passe. Usa uma cópia autorizada sem proteção.')
        if doc.is_repaired:
            raise ValueError('PDF danificado. Usa uma cópia válida.')
        if not 1 <= len(doc) <= MAX_PAGES:
            raise ValueError('São aceites certidões com 1 a 10 páginas nesta versão.')
        partes = [p.get_text(sort=False) for p in doc]
        sem_texto = [str(i) for i, t in enumerate(partes, 1) if sum(c.isalnum() for c in t) < 40]
        if sem_texto:
            raise ValueError('Texto insuficiente nas páginas ' + ', '.join(sem_texto) + '. Pode ser um PDF digitalizado; OCR ainda não implementado.')
        texto = '\n\n'.join(partes)
        if len(texto) > MAX_CHARS:
            raise ValueError('Texto demasiado longo para esta versão. Não será cortado automaticamente.')
        page = doc[0]
        scale = min(1.5, 1100 / max(page.rect.width, page.rect.height))
        preview = page.get_pixmap(matrix=pymupdf.Matrix(scale, scale), alpha=False).tobytes('png')
        return {'texto': texto, 'paginas': len(doc), 'sha256_pdf': hashlib.sha256(raw).hexdigest(),
                'sha256_texto': hashlib.sha256(texto.encode('utf-8')).hexdigest(), 'preview': preview}
