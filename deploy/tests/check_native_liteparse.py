"""Exercise the unmodified native parser adapter against real synthetic files."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
from reportlab.pdfgen.canvas import Canvas
from docx import Document
from openpyxl import Workbook
from pptx import Presentation
from pptx.util import Inches
from PIL import Image, ImageDraw, ImageFont
from deeptutor.services.parsing.engines.liteparse.engine import LiteParseParser
from deeptutor.services.parsing.engines.liteparse.config import LiteParseConfig


def main():
    parser = LiteParseParser()
    config = LiteParseConfig(image_mode="off", extract_links=True, extract_images=True)
    assert parser.is_ready(config).ready
    with TemporaryDirectory(prefix="native-liteparse-") as temp:
        root = Path(temp)
        pdf = root / "source.pdf"
        canvas = Canvas(str(pdf))
        for number, body in [(1, "Foundations connect evidence to understanding."), (2, "Practice tests whether an idea transfers to a new problem.")]:
            canvas.drawString(40, 550, "Synthetic learning " + body)
            canvas.drawString(40, 525, "This is substantive body text in a two-page source document.")
            canvas.showPage()
        canvas.save()
        docx = root / "source.docx"
        document = Document(); document.add_paragraph("Synthetic learning document"); document.save(docx)
        xlsx = root / "source.xlsx"
        workbook = Workbook(); workbook.active["A1"] = "Synthetic learning table"; workbook.save(xlsx)
        pptx = root / "source.pptx"
        presentation = Presentation(); slide = presentation.slides.add_slide(presentation.slide_layouts[6])
        slide.shapes.add_textbox(Inches(1), Inches(1), Inches(6), Inches(1)).text = "Synthetic learning slide"
        presentation.save(pptx)
        formats = []
        for source in [pdf, docx, xlsx, pptx]:
            output = root / source.suffix[1:]; output.mkdir()
            parser.parse(source, output, config=config)
            text = (output / (source.stem + ".md")).read_text(encoding="utf-8")
            assert "Synthetic learning" in text, source.suffix + " text missing"
            if source == pdf:
                pages = json.loads((output / "source_content_list.json").read_text(encoding="utf-8"))
                assert {p["page_idx"] for p in pages} == {0, 1}
                assert all(p["type"] == "text" for p in pages)
            assert not (output / "images").exists(), "Original adapter must remove empty image directory"
            formats.append(source.suffix)
        # A real raster source and scanned PDF force native OCR rather than
        # succeeding through a PDF text layer. No network or provider is used.
        image = Image.new("RGB", (1400, 900), "white")
        draw = ImageDraw.Draw(image)
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 48)
        draw.text((100, 300), "Learning connects ideas and evidence.", fill="black", font=font)
        draw.text((100, 390), "Practice makes understanding stronger.", fill="black", font=font)
        raster = root / "scan.png"; image.save(raster)
        scanned = root / "scanned.pdf"
        canvas = Canvas(str(scanned), pagesize=(700, 450))
        canvas.drawImage(str(raster), 0, 0, width=700, height=450)
        canvas.showPage(); canvas.save()
        for source in [raster, scanned]:
            output = root / (source.stem + "-ocr"); output.mkdir()
            parser.parse(source, output, config=LiteParseConfig(image_mode="off", extract_images=False))
            text = (output / (source.stem + ".md")).read_text(encoding="utf-8")
            assert "Learning connects ideas" in text, source.suffix + " actual OCR missing"
            pages = json.loads((output / (source.stem + "_content_list.json")).read_text(encoding="utf-8"))
            assert {p["page_idx"] for p in pages} == {0}
        # Exercise the original public link/image result, not a mocked adapter.
        linked = root / "linked.pdf"
        canvas = Canvas(str(linked))
        canvas.drawString(40, 550, "Read the learning reference here.")
        canvas.linkURL("https://example.com/learning-reference", (40, 540, 450, 565))
        canvas.drawImage(str(raster), 40, 160, width=400, height=250)
        canvas.showPage(); canvas.save()
        output = root / "linked-output"; output.mkdir()
        parser.parse(linked, output, config=LiteParseConfig(image_mode="off", extract_links=True, extract_images=True))
        text = (output / "linked.md").read_text(encoding="utf-8")
        assert "https://example.com/learning-reference" in text, "Native extracted link missing"
        assets = [p for p in (output / "images").iterdir() if p.is_file()]
        assert assets, "Native embedded image export missing"
        limited = root / "limited"; limited.mkdir()
        parser.parse(pdf, limited, config=LiteParseConfig(image_mode="off", max_pages=1))
        pages = json.loads((limited / "source_content_list.json").read_text(encoding="utf-8"))
        assert {p["page_idx"] for p in pages} == {0}
        assert "Practice tests" not in (limited / "source.md").read_text(encoding="utf-8")
    print(json.dumps({"originalAdapter":True,"actualFormats":formats,"twoPhysicalPdfPageReferences":True,"originalMaxPages":True,"originalEmptyImageCleanup":True,"actualRasterAndScannedPdfOcr":True,"nativeLinkAndEmbeddedImage":True,"externalNetwork":False,"modelTurns":0,"limit":"Synthetic original PDF/DOCX/XLSX/PPTX/raster/scanned-PDF parsing only; all original supported formats and full configured workflows remain required."}))


if __name__ == "__main__":
    main()
