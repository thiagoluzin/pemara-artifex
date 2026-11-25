"""CPU-only, local two-performer pose measurements for bounded Cinema review clips."""
import json
import os
import sys

import cv2
import numpy as np
import onnxruntime as ort
import torch


def persons(image, detector):
    height, width = image.shape[:2]
    scale = 640 / max(width, height)
    crop = cv2.resize(image, (round(width*scale), round(height*scale)))
    canvas = np.full((640, 640, 3), 114, np.float32)
    canvas[:crop.shape[0], :crop.shape[1]] = crop
    raw = detector.run(None, {detector.get_inputs()[0].name: canvas.transpose(2, 0, 1)[None]})[0][0]
    grids, strides = [], []
    for stride in (8, 16, 32):
        side = 640 // stride
        yy, xx = np.mgrid[:side, :side]
        grids.append(np.stack((xx, yy), -1).reshape(-1, 2))
        strides.append(np.full((side*side, 1), stride))
    step = np.concatenate(strides)
    mid = (raw[:, :2]+np.concatenate(grids))*step/scale
    size = np.exp(raw[:, 2:4])*step/scale
    boxes = np.concatenate((mid-size/2, size), axis=1)
    scores = raw[:, 4]*raw[:, 5]
    keep = cv2.dnn.NMSBoxes(boxes.tolist(), scores.tolist(), .24, .46)
    return [boxes[k] for k in np.asarray(keep).reshape(-1)]


def skeletons(image, boxes, model):
    crops, transforms = [], []
    for x, y, w, h in boxes:
        scale = min(288/(1.25*w), 384/(1.25*h))
        matrix = np.float32([[scale, 0, 144-(x+w/2)*scale], [0, scale, 192-(y+h/2)*scale]])
        crop = cv2.warpAffine(image, matrix, (288, 384))[:, :, ::-1].astype(np.float32)
        crop -= [123.675,116.28,103.53]
        crop /= [58.395,57.12,57.375]
        crops.append(crop.transpose(2,0,1))
        transforms.append(matrix)
    batch = np.zeros((5,3,384,288),np.float32)
    batch[:len(crops)] = crops
    with torch.inference_mode():
        xx, yy = (o.numpy() for o in model(torch.from_numpy(batch)))
    result = []
    for i, matrix in enumerate(transforms):
        x, y = xx[i,:17], yy[i,:17]
        confidence = np.minimum(x.max(1),y.max(1))
        points = np.stack((x.argmax(1)/2, y.argmax(1)/2),1)
        pos = (points-matrix[:,2])/matrix[0,0]/[image.shape[1],image.shape[0]]
        result.append([list(map(float,np.round(q,4))) if c>.28 else None for q,c in zip(pos,confidence)])
    return result


def inspect(path):
    torch.set_num_threads(4)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 4
    detector = ort.InferenceSession(os.environ['ARTIFEX_PERSON_ONNX'],opts,providers=['CPUExecutionProvider'])
    pose = torch.jit.load(os.environ['ARTIFEX_POSE_TORCHSCRIPT'],map_location='cpu').float().eval()
    from pathlib import Path
    if Path(path).suffix.lower() in ('.png','.jpg','.jpeg','.webp'):
        image=cv2.imdecode(np.fromfile(path,np.uint8),cv2.IMREAD_COLOR)
        if image is None: raise ValueError('Imagem ilegível.')
        boxes=sorted(persons(image,detector),key=lambda b:b[0]+b[2]/2)
        joints=skeletons(image,boxes,pose) if len(boxes)==2 else []
        return dict(fps=24,frames=1,sampleStride=1,samples=[dict(frame=0,actors=[dict(joints=j) for j in joints])],
                    extended=[],extensionWindows=[],uncertain=[] if joints else [0])
    video = cv2.VideoCapture(path)
    fps = video.get(cv2.CAP_PROP_FPS)
    count = int(video.get(cv2.CAP_PROP_FRAME_COUNT))
    if not (1 <= count <= 300 and 1 <= fps <= 60):
        raise ValueError('O perfil de análise aceita até 300 quadros.')
    samples, spans = [], []
    previous = None
    for frame in range(count):
        if not video.grab(): raise ValueError('Falha ao decodificar o take.')
        if frame % 3: continue
        ok, image = video.retrieve()
        if not ok: raise ValueError('Falha ao ler o quadro.')
        boxes = persons(image, detector)
        points = []
        if len(boxes)==2:
            boxes.sort(key=lambda box: box[0]+box[2]/2)
            centers = np.array([(x+w/2,y+h/2) for x,y,w,h in boxes])
            if previous is not None:
                if np.linalg.norm(centers[::-1]-previous)<np.linalg.norm(centers-previous):
                    boxes.reverse();centers=centers[::-1]
            previous=centers
            if np.linalg.norm((centers[0]-centers[1])/[image.shape[1],image.shape[0]])>.075:
                points = skeletons(image, boxes, pose)
        extended = False
        actors = []
        for joints in points:
            hips = [joints[k] for k in (11,12) if joints[k]]
            hip = np.mean(hips,axis=0) if hips else None
            actors.append(dict(hip=hip.tolist() if hip is not None else None, joints=joints))
        if len(actors)==2 and all(a['hip'] is not None for a in actors):
            for a in actors:
                hx,hy=a['hip']
                extended |= any(p and abs(p[0]-hx)>.085 and p[1]<hy+.12 for p in a['joints'][15:17])
        samples.append(dict(frame=frame,actors=actors))
        if extended:
            if spans and spans[-1][1]==frame-3: spans[-1][1]=frame
            else: spans.append([frame,frame])
    video.release()
    return dict(fps=fps,frames=count,sampleStride=3,samples=samples,
                extensionWindows=spans,
                extended=[span for span in spans if (span[1]-span[0])/fps>=.35],
                uncertain=[s['frame'] for s in samples if len(s['actors'])!=2 or any(a['hip'] is None for a in s['actors'])])


if __name__=='__main__':
    print(json.dumps(inspect(sys.argv[1]),allow_nan=False))
