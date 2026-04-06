import pytest

from code.svs_pai_eas_demo.core.pai_eas_client import PaiEasClient, parse_boxes


def test_parse_boxes_reads_label_and_coordinates():
    payload = {
        "boxes": [
            {
                "label": "Sperm",
                "confidence": 0.93,
                "x1": 10,
                "y1": 20,
                "x2": 30,
                "y2": 40,
            }
        ]
    }
    boxes = parse_boxes(payload)
    assert len(boxes) == 1
    assert boxes[0].label == "Sperm"
    assert boxes[0].confidence == 0.93


def test_parse_boxes_handles_empty_payload():
    assert parse_boxes({}) == []


def test_parse_boxes_supports_nested_path_and_field_mapping():
    payload = {
        "data": {
            "detections": [
                {
                    "class_name": "Sperm",
                    "score": 0.91,
                    "left": 1,
                    "top": 2,
                    "right": 11,
                    "bottom": 12,
                }
            ]
        }
    }
    boxes = parse_boxes(
        payload,
        boxes_path="data.detections",
        field_map={
            "label": "class_name",
            "confidence": "score",
            "x1": "left",
            "y1": "top",
            "x2": "right",
            "y2": "bottom",
        },
    )
    assert len(boxes) == 1
    assert boxes[0].label == "Sperm"
    assert boxes[0].x2 == 11.0


def test_parse_boxes_handles_none_boxes():
    assert parse_boxes({"boxes": None}) == []


def test_parse_boxes_rejects_non_list_boxes():
    with pytest.raises(ValueError, match="boxes"):
        parse_boxes({"boxes": "not-a-list"})


def test_parse_boxes_rejects_missing_required_fields():
    with pytest.raises(ValueError, match="missing required fields: confidence"):
        parse_boxes(
            {
                "boxes": [
                    {
                        "label": "Sperm",
                        "x1": 10,
                        "y1": 20,
                        "x2": 30,
                        "y2": 40,
                    }
                ]
            }
        )


class _FakeResponse:
    def __init__(self, payload=None, json_error=None):
        self._payload = payload
        self._json_error = json_error

    def raise_for_status(self):
        return None

    def json(self):
        if self._json_error is not None:
            raise self._json_error
        return self._payload


def test_infer_image_raises_clear_error_for_invalid_json(tmp_path, monkeypatch):
    image_path = tmp_path / "patch.jpg"
    image_path.write_bytes(b"fake-image")

    def fake_post(*args, **kwargs):
        return _FakeResponse(json_error=ValueError("invalid json"))

    monkeypatch.setattr("code.svs_pai_eas_demo.core.pai_eas_client.requests.post", fake_post)

    client = PaiEasClient("https://example.com", "token", 5)
    with pytest.raises(ValueError, match="not valid JSON"):
        client.infer_image(str(image_path))


def test_infer_image_raises_clear_error_for_non_object_json(tmp_path, monkeypatch):
    image_path = tmp_path / "patch.jpg"
    image_path.write_bytes(b"fake-image")

    def fake_post(*args, **kwargs):
        return _FakeResponse(payload=[])

    monkeypatch.setattr("code.svs_pai_eas_demo.core.pai_eas_client.requests.post", fake_post)

    client = PaiEasClient("https://example.com", "token", 5)
    with pytest.raises(ValueError, match="top-level must be an object"):
        client.infer_image(str(image_path))


def test_infer_image_uses_auth_prefix_request_path_and_nested_boxes(tmp_path, monkeypatch):
    image_path = tmp_path / "patch.jpg"
    image_path.write_bytes(b"fake-image")
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured["kwargs"] = kwargs
        return _FakeResponse(
            payload={
                "result": {
                    "boxes": [
                        {
                            "name": "Sperm",
                            "score": 0.88,
                            "left": 5,
                            "top": 6,
                            "right": 15,
                            "bottom": 16,
                        }
                    ]
                }
            }
        )

    monkeypatch.setattr("code.svs_pai_eas_demo.core.pai_eas_client.requests.post", fake_post)

    client = PaiEasClient(
        endpoint="https://example.com",
        token="abc123",
        timeout_seconds=5,
        authorization_prefix="Bearer",
        request_path="/api/predict/demo",
        boxes_path="result.boxes",
        box_field_map={
            "label": "name",
            "confidence": "score",
            "x1": "left",
            "y1": "top",
            "x2": "right",
            "y2": "bottom",
        },
    )
    boxes = client.infer_image(str(image_path))
    assert captured["url"] == "https://example.com/api/predict/demo"
    assert captured["kwargs"]["headers"]["Authorization"] == "Bearer abc123"
    assert captured["kwargs"]["json"]["image_base64"]
    assert len(boxes) == 1
    assert boxes[0].label == "Sperm"


def test_infer_image_supports_gradio_sse_mode(tmp_path, monkeypatch):
    image_path = tmp_path / "patch.png"
    image_path.write_bytes(b"fake-image")
    captured = {"upload": None, "predict": None, "get": None}

    def fake_post(url, **kwargs):
        if url.endswith("/gradio_api/upload"):
            captured["upload"] = (url, kwargs)
            return _FakeResponse(payload=["/tmp/gradio/uploaded.png"])
        captured["predict"] = (url, kwargs)
        return _FakeResponse(payload={"event_id": "evt-123"})

    class _FakeSseResponse:
        def __init__(self, text):
            self.text = text

        def raise_for_status(self):
            return None

    def fake_get(url, **kwargs):
        captured["get"] = (url, kwargs)
        return _FakeSseResponse(
            'data: {"msg":"process_completed","event_id":"evt-123","output":{"data":[{"path":"annotated.webp"},{"summary":[{"name":"Spermatocyte","confidence":0.55,"box":{"x1":1,"y1":2,"x2":3,"y2":4}}]}],"success":true}}\n'
        )

    monkeypatch.setattr("code.svs_pai_eas_demo.core.pai_eas_client.requests.post", fake_post)
    monkeypatch.setattr("code.svs_pai_eas_demo.core.pai_eas_client.requests.get", fake_get)

    client = PaiEasClient(
        endpoint="https://example.com",
        token="abc123",
        timeout_seconds=5,
        request_format="gradio_sse",
        request_path="/gradio_api/call/predict",
        extra_body={
            "confidence_threshold": 0.25,
            "image_height": 640,
            "image_width": 640,
        },
        boxes_path="summary",
        box_field_map={
            "label": "name",
            "confidence": "confidence",
            "x1": "box.x1",
            "y1": "box.y1",
            "x2": "box.x2",
            "y2": "box.y2",
        },
    )
    boxes = client.infer_image(str(image_path))
    assert captured["upload"][0] == "https://example.com/gradio_api/upload"
    assert captured["predict"][0] == "https://example.com/gradio_api/call/predict"
    assert captured["get"][0] == "https://example.com/gradio_api/queue/data"
    assert captured["predict"][1]["json"]["data"][0]["path"] == "/tmp/gradio/uploaded.png"
    assert captured["predict"][1]["json"]["data"][1:] == [0.25, 640, 640]
    assert "session_hash" in captured["predict"][1]["json"]
    assert captured["get"][1]["params"]["session_hash"] == captured["predict"][1]["json"]["session_hash"]
    assert len(boxes) == 1
    assert boxes[0].label == "Spermatocyte"
    assert boxes[0].x2 == 3.0
