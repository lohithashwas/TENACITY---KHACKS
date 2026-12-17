from unittest.mock import MagicMock, patch

from phcc import camera
from phcc.config import CONFIG, Config


def test_config_defaults_use_external_usb_camera_and_port_8005():
    assert CONFIG.camera_name == "USB Camera"
    assert CONFIG.camera_index == 1
    assert CONFIG.server_host == "127.0.0.1"
    assert CONFIG.server_port == 8005


def test_resolve_camera_index_prefers_matching_name():
    devices = ["HP Wide Vision HD Camera", "USB Camera"]
    assert camera.resolve_camera_index(CONFIG, devices=devices) == (1, "USB Camera")

    reordered = ["USB Camera", "HP Wide Vision HD Camera"]
    assert camera.resolve_camera_index(CONFIG, devices=reordered) == (0, "USB Camera")

    cfg = Config(camera_index=1, camera_name="usb camera")
    assert camera.resolve_camera_index(cfg, devices=devices) == (1, "USB Camera")


def test_resolve_camera_index_falls_back_when_not_found():
    devices = ["HP Wide Vision HD Camera"]
    assert camera.resolve_camera_index(CONFIG, devices=devices) == (1, None)

    cfg = Config(camera_index=0, camera_name="")
    assert camera.resolve_camera_index(cfg, devices=devices) == (0, "HP Wide Vision HD Camera")


def test_open_camera_uses_resolved_index_and_sets_resolution():
    fake_cap = MagicMock()
    fake_cap.isOpened.return_value = True
    with patch("phcc.camera.list_dshow_cameras", return_value=["HP Wide Vision HD Camera", "USB Camera"]), \
         patch("phcc.camera.cv2.VideoCapture", return_value=fake_cap) as vc:
        cap = camera.open_camera(CONFIG)
    assert cap is fake_cap
    vc.assert_called_once_with(1, camera.cv2.CAP_DSHOW)
    fake_cap.set.assert_any_call(camera.cv2.CAP_PROP_FRAME_WIDTH, CONFIG.capture_width)
    fake_cap.set.assert_any_call(camera.cv2.CAP_PROP_FRAME_HEIGHT, CONFIG.capture_height)


def test_open_camera_skips_resolution_when_disabled():
    fake_cap = MagicMock()
    fake_cap.isOpened.return_value = True
    with patch("phcc.camera.list_dshow_cameras", return_value=["USB Camera"]), \
         patch("phcc.camera.cv2.VideoCapture", return_value=fake_cap) as vc:
        camera.open_camera(CONFIG, set_resolution=False)
    vc.assert_called_once_with(0, camera.cv2.CAP_DSHOW)
    fake_cap.set.assert_not_called()
