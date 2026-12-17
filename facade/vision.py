"""Single-frame diagnostic. Masks cannot authorise an IFC opening."""

import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from PIL import Image


def seg(image, weights):
    import onnxruntime as ort

    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 4
    net = ort.InferenceSession(str(weights), opt, providers=["CPUExecutionProvider"])
    rgb = np.asarray(image.resize((512, 512), Image.Resampling.BILINEAR)) / 255.0
    x = ((rgb - [0.485, 0.456, 0.406]) / [0.229, 0.224, 0.225]).astype("float32")
    logits = net.run(None, {net.get_inputs()[0].name: x.transpose(2, 0, 1)[None]})[0][0]
    if logits.shape[0] != 150:
        raise ValueError("Expected ADE20K logits")
    return logits.argmax(0).astype("uint8")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--onnx", type=Path)
    p.add_argument("--sam", type=Path)
    p.add_argument("--boxes", type=Path)
    a = p.parse_args()
    if not (a.onnx or a.sam) or (a.sam and not a.boxes):
        p.error("Specify --onnx and/or --sam with --boxes")
    im = Image.open(a.image).convert("RGB")
    a.out.mkdir(parents=True, exist_ok=False)
    if a.onnx:
        labels = seg(im, a.onnx)
        np.save(a.out / "ade.npy", labels)
        print("Class 8 pixels at logit resolution:", int((labels == 8).sum()))
    if a.sam:
        import torch
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor

        spec = json.loads(a.boxes.read_text(encoding="utf8"))
        boxes = np.array(spec["boxes"], dtype=float)
        bounds = np.array([spec["width"], spec["height"]] * 2)
        if (
            boxes.ndim != 2
            or boxes.shape[1] != 4
            or not len(boxes)
            or not np.isfinite(boxes).all()
            or (boxes < 0).any()
            or (boxes > bounds).any()
            or (boxes[:, 2:] <= boxes[:, :2]).any()
            or not np.isclose(im.width * spec["height"], im.height * spec["width"])
        ):
            raise ValueError("Invalid prompts or mismatched aspect ratio")
        im.thumbnail((1600, 1600))
        boxes *= np.array(im.size * 2) / bounds
        rgb = np.array(im)
        net = build_sam2("configs/sam2.1/sam2.1_hiera_t.yaml", str(a.sam), device="cpu")
        pred = SAM2ImagePredictor(net)
        masks, scores = [], []
        with torch.inference_mode():
            pred.set_image(rgb)
            for box in boxes:
                candidates, q, _ = pred.predict(
                    box=box.astype("float32"), multimask_output=True
                )
                masks.append(candidates[q.argmax()].astype(bool))
                scores.append(float(q.max()))
        np.savez_compressed(
            a.out / "sam.npz",
            masks=masks,
            scores=scores,
            boxes=boxes,
            image_sha256=hashlib.sha256(a.image.read_bytes()).hexdigest(),
        )
        overlay = rgb.copy()
        selected = np.any(masks, axis=0)
        overlay[selected] = 0.45 * rgb[selected] + 0.55 * np.array([0, 240, 180])
        Image.fromarray(overlay).save(a.out / "overlay.png")
        print("Nonempty candidate masks:", sum(m.any() for m in masks))


if __name__ == "__main__":
    main()
