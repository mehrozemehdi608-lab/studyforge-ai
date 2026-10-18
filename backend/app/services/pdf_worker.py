"""Standalone worker: no ASGI bootstrap, database access, or retained PDF files."""
import json
import os
from pathlib import Path
import sys


def main():
    # Keep a private protocol descriptor; native parser diagnostics must not enter it.
    protocol = os.fdopen(os.dup(sys.stdout.fileno()), 'w', encoding='utf-8')
    with open(os.devnull, 'w') as sink:
        os.dup2(sink.fileno(), sys.stdout.fileno())
        os.dup2(sink.fileno(), sys.stderr.fileno())
    stage = 'setup'
    try:
        if sys.platform == 'linux':
            import resource
            for kind, requested in ((resource.RLIMIT_CPU, 5), (resource.RLIMIT_AS, 256 * 1024**2)):
                _, hard = resource.getrlimit(kind)
                limit = requested if hard == resource.RLIM_INFINITY else min(requested, hard)
                resource.setrlimit(kind, (limit, limit))
            resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        # -I ignores ambient PYTHONPATH. The parent supplies the installed package root.
        sys.path.insert(0, sys.argv[1])
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from pdf_core import PdfFailure, extract_pages, PUBLIC_MAX_PDF_BYTES
        stage = 'extract'
        data = sys.stdin.buffer.read(PUBLIC_MAX_PDF_BYTES + 1)
        if len(data) > PUBLIC_MAX_PDF_BYTES:
            raise PdfFailure(413, 'PDF exceeds the 4 MB upload limit.')
        result = {'pages': extract_pages(data, 20, 100_000)}
    except MemoryError:
        result = {'status': 503, 'detail': 'PDF processing capacity reached. Try a smaller file later.'}
    except Exception as error:
        if stage == 'extract' and isinstance(error, PdfFailure):
            result = {'status': error.status_code, 'detail': error.detail}
        else:
            result = {'status': 500, 'detail': 'PDF worker could not initialize. Contact the demo maintainer.'}
    protocol.write(json.dumps(result, ensure_ascii=True))
    protocol.flush()
    protocol.close()


if __name__ == '__main__':
    main()
