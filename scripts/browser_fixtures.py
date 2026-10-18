from pathlib import Path
# An isolated end-to-end workspace avoids changing the user's real database.
import pymupdf
root=Path('.audit');root.mkdir(exist_ok=True)
with pymupdf.open() as pdf:
 page=pdf.new_page()
 page.insert_text((50,50),'Physics lecture notes\nGravity\nGravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.\nAcceleration is the rate of change of velocity.')
 pdf.save(root/'physics-notes.pdf')
with pymupdf.open() as pdf:
 pdf.new_page();pdf.save(root/'scan-without-text.pdf')
(root/'not-a-pdf.txt').write_text('This is not a PDF.')
