import cv2
import numpy as np
import pytest
from PIL import Image

from app.generation import scene_lighting as light


def test_shared_drift_is_blocked_and_midshot_flash_is_located(tmp_path):
    points = [dict(name=name, x=x, y=.5) for name, x in (("parede",.2),("batente",.5),("bancada",.8))]
    original = tmp_path / "original.png"
    drift = tmp_path / "drift.png"
    Image.new("RGB",(160,90),(100,100,100)).save(original)
    Image.new("RGB",(160,90),(125,100,88)).save(drift)
    profile = light.save_profile(tmp_path,original,"asset",dict(points=points,direction="Luz fixa."))
    assert light.read_profile(tmp_path) == profile
    light.check_anchors(profile,[original,original.read_bytes()])
    with pytest.raises(light.LightingError,match="inicial"):
        light.check_anchors(profile,[drift,drift])
    with pytest.raises(light.LightingError,match="final"):
        light.check_anchors(profile,[original,drift])
    video = tmp_path / "take.avi"
    writer = cv2.VideoWriter(str(video),cv2.VideoWriter_fourcc(*"MJPG"),24,(160,90))
    assert writer.isOpened()
    for level in [100,100,145,145,100]:
        writer.write(np.full((90,160,3),level,dtype=np.uint8))
    writer.release()
    report = light.inspect_video(profile,video)
    assert report["frames"] == 5
    assert [(r["startFrame"],r["endFrame"]) for r in report["intervals"]] == [(2,3)]


def test_failed_first_save_still_allows_read_and_retry(tmp_path):
    image = tmp_path / "photo.png"
    Image.new("RGB",(100,100)).save(image)
    points = [dict(name=str(i),x=.2+i*.2,y=.5) for i in range(3)]
    with pytest.raises(light.LightingError):
        light.save_profile(tmp_path,image,"asset",dict(points=points,direction="luz",mode="angle"))
    assert light.read_profile(tmp_path) is None
    profile = light.save_profile(tmp_path,image,"asset",dict(points=points,direction="luz"))
    with pytest.raises(light.LightingError,match="mudou"):
        light.save_profile(tmp_path,image,"asset",dict(points=points,direction="nova luz"))
    assert light.read_profile(tmp_path) == profile
