"""Pluggable handwriting recognizers. To add an engine: subclass Recognizer, add to REGISTRY."""
import cv2
import numpy as np
from . import ocr


class Recognizer:
    name = "base"

    def available(self):
        return True

    def recognize(self, img):
        """img: BGR or gray numpy array of one cropped value. Returns (text, confidence 0..1)."""
        raise NotImplementedError


class TesseractRecognizer(Recognizer):
    name = "tesseract"

    def available(self):
        return ocr.available()

    def recognize(self, img):
        import pytesseract
        g = img if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        try:
            d = pytesseract.image_to_data(g, lang="eng", config="--psm 7", output_type=pytesseract.Output.DICT)
            words = [(w, float(c)) for w, c in zip(d["text"], d["conf"]) if w.strip() and float(c) >= 0]
            if not words:
                return "", 0.0
            return " ".join(w for w, _ in words), sum(c for _, c in words) / len(words) / 100
        except Exception:
            return "", 0.0


class TrOCRRecognizer(Recognizer):
    """microsoft/trocr-base-handwritten. Needs torch + transformers; model downloads once and is cached."""
    name = "trocr"
    _model = None

    def available(self):
        try:
            import torch, transformers  # noqa
            return True
        except Exception:
            return False

    def _load(self):
        if TrOCRRecognizer._model is None:
            from transformers import TrOCRProcessor, VisionEncoderDecoderModel
            p = TrOCRProcessor.from_pretrained("microsoft/trocr-base-handwritten")
            m = VisionEncoderDecoderModel.from_pretrained("microsoft/trocr-base-handwritten").eval()
            TrOCRRecognizer._model = (p, m)
        return TrOCRRecognizer._model

    def recognize(self, img):
        import torch
        from PIL import Image
        p, m = self._load()
        rgb = cv2.cvtColor(img, cv2.COLOR_GRAY2RGB) if img.ndim == 2 else cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
        pix = p(images=Image.fromarray(rgb), return_tensors="pt").pixel_values
        with torch.no_grad():
            out = m.generate(pix, max_new_tokens=40, output_scores=True, return_dict_in_generate=True)
        text = p.batch_decode(out.sequences, skip_special_tokens=True)[0]
        try:
            conf = float(torch.exp(m.compute_transition_scores(out.sequences, out.scores, normalize_logits=True)).mean())
        except Exception:
            conf = 0.5
        return text.strip(), conf


REGISTRY = {"trocr": TrOCRRecognizer, "tesseract": TesseractRecognizer}


def get(name=None):
    """Default: TrOCR if installed, else Tesseract. Returns a recognizer or None."""
    order = [name] if name else ["trocr", "tesseract"]
    for n in order:
        r = REGISTRY[n]()
        if r.available():
            return r
    return None
