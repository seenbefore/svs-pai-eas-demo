from base64 import b64encode
import json
import mimetypes
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from .models import BoundingBox


def _get_nested_value(payload: dict, dotted_path: str) -> Any:
    current: Any = payload
    if not dotted_path:
        return current

    for key in dotted_path.split("."):
        if not isinstance(current, dict):
            raise ValueError(
                f"PAI-EAS response path '{dotted_path}' is invalid at '{key}'."
            )
        if key not in current:
            return []
        current = current[key]
    return current


def _get_item_value(item: dict, dotted_path: str) -> Any:
    current: Any = item
    for key in dotted_path.split("."):
        if not isinstance(current, dict) or key not in current:
            raise KeyError(dotted_path)
        current = current[key]
    return current


def parse_boxes(
    payload: dict,
    boxes_path: str = "boxes",
    field_map: Optional[Dict[str, str]] = None,
) -> List[BoundingBox]:
    field_map = field_map or {
        "label": "label",
        "confidence": "confidence",
        "x1": "x1",
        "y1": "y1",
        "x2": "x2",
        "y2": "y2",
    }
    raw_boxes = _get_nested_value(payload, boxes_path)
    if raw_boxes is None:
        return []
    if not isinstance(raw_boxes, list):
        raise ValueError(
            f"PAI-EAS response field at path '{boxes_path}' must be a list or null."
        )

    boxes: List[BoundingBox] = []
    required_fields = ("label", "confidence", "x1", "y1", "x2", "y2")
    for index, item in enumerate(raw_boxes):
        if not isinstance(item, dict):
            raise ValueError(
                f"PAI-EAS response box at index {index} must be an object."
            )

        missing_fields = [
            field
            for field in required_fields
            if _field_missing(item, field_map[field])
        ]
        if missing_fields:
            missing_fields_text = ", ".join(missing_fields)
            raise ValueError(
                f"PAI-EAS response box at index {index} is missing required fields: "
                f"{missing_fields_text}."
            )

        boxes.append(
            BoundingBox(
                label=_get_item_value(item, field_map["label"]),
                confidence=float(_get_item_value(item, field_map["confidence"])),
                x1=float(_get_item_value(item, field_map["x1"])),
                y1=float(_get_item_value(item, field_map["y1"])),
                x2=float(_get_item_value(item, field_map["x2"])),
                y2=float(_get_item_value(item, field_map["y2"])),
            )
        )

    return boxes


def _field_missing(item: dict, dotted_path: str) -> bool:
    try:
        _get_item_value(item, dotted_path)
    except KeyError:
        return True
    return False


class PaiEasClient:
    def __init__(
        self,
        endpoint: str,
        token: str,
        timeout_seconds: int,
        authorization_prefix: str = "",
        request_path: str = "",
        request_format: str = "json_base64",
        request_field: str = "image_base64",
        extra_body: Optional[Dict[str, Any]] = None,
        boxes_path: str = "boxes",
        box_field_map: Optional[Dict[str, str]] = None,
        content_type: Optional[str] = None,
    ):
        self.endpoint = endpoint.rstrip("/")
        self.token = token
        self.timeout_seconds = timeout_seconds
        self.authorization_prefix = authorization_prefix.strip()
        self.request_path = request_path.strip()
        self.request_format = request_format
        self.request_field = request_field
        self.extra_body = extra_body or {}
        self.boxes_path = boxes_path
        self.box_field_map = box_field_map
        self.content_type = content_type

    def _build_url(self) -> str:
        if not self.request_path:
            return self.endpoint
        return f"{self.endpoint}/{self.request_path.lstrip('/')}"

    def _build_upload_url(self) -> str:
        return f"{self.endpoint}/gradio_api/upload"

    def _build_authorization_header(self) -> str:
        if not self.authorization_prefix:
            return self.token
        prefix = f"{self.authorization_prefix} "
        if self.token.startswith(prefix):
            return self.token
        return f"{prefix}{self.token}"

    def infer_image(self, image_path: str) -> List[BoundingBox]:
        image_bytes = Path(image_path).read_bytes()
        upload_mime_type = mimetypes.guess_type(image_path)[0] or "application/octet-stream"
        post_kwargs: Dict[str, Any] = {
            "headers": {
                "Authorization": self._build_authorization_header(),
            },
            "timeout": self.timeout_seconds,
        }

        if self.request_format == "json_base64":
            payload = {
                **self.extra_body,
                self.request_field: b64encode(image_bytes).decode("utf-8"),
            }
            post_kwargs["json"] = payload
            post_kwargs["headers"]["Content-Type"] = self.content_type or "application/json"
        elif self.request_format == "raw_binary":
            post_kwargs["data"] = image_bytes
            post_kwargs["headers"]["Content-Type"] = (
                self.content_type or "application/octet-stream"
            )
        elif self.request_format == "gradio_sse":
            upload_response = requests.post(
                self._build_upload_url(),
                headers={"Authorization": self._build_authorization_header()},
                files=[
                    (
                        "files",
                        (
                            Path(image_path).name,
                            image_bytes,
                            upload_mime_type,
                        ),
                    )
                ],
                timeout=self.timeout_seconds,
            )
            upload_response.raise_for_status()
            try:
                uploaded_files = upload_response.json()
            except ValueError as exc:
                raise ValueError("Gradio upload response is not valid JSON.") from exc

            if not isinstance(uploaded_files, list) or not uploaded_files:
                raise ValueError("Gradio upload response did not return a file path.")

            uploaded_path = uploaded_files[0]
            if not isinstance(uploaded_path, str):
                raise ValueError("Gradio upload response file path must be a string.")

            gradio_file = {
                "path": uploaded_path,
                "url": f"{self.endpoint}/gradio_api/file={uploaded_path}",
                "size": len(image_bytes),
                "orig_name": Path(image_path).name,
                "mime_type": upload_mime_type,
                "is_stream": False,
                "meta": {"_type": "gradio.FileData"},
            }
            session_hash = "svs" + uuid.uuid4().hex[:10]
            payload = {
                "data": [
                    gradio_file,
                    self.extra_body.get("confidence_threshold", 0.25),
                    self.extra_body.get("image_height", 640),
                    self.extra_body.get("image_width", 640),
                ],
                "event_data": None,
                "fn_index": self.extra_body.get("fn_index", 0),
                "trigger_id": self.extra_body.get("trigger_id", 15),
                "session_hash": session_hash,
            }
            post_kwargs["json"] = payload
            post_kwargs["headers"]["Content-Type"] = self.content_type or "application/json"
        else:
            raise ValueError(
                "PAI-EAS request_format must be 'json_base64', 'raw_binary' or 'gradio_sse'."
            )

        response = requests.post(self._build_url(), **post_kwargs)
        response.raise_for_status()

        if self.request_format == "gradio_sse":
            return self._parse_gradio_queue_response(response, session_hash)

        try:
            response_payload = response.json()
        except ValueError as exc:
            raise ValueError("PAI-EAS response body is not valid JSON.") from exc

        if not isinstance(response_payload, dict):
            raise ValueError("PAI-EAS response JSON top-level must be an object.")

        return parse_boxes(
            response_payload,
            boxes_path=self.boxes_path,
            field_map=self.box_field_map,
        )

    def _parse_gradio_queue_response(self, response, session_hash: str) -> List[BoundingBox]:
        try:
            event_payload = response.json()
        except ValueError as exc:
            raise ValueError("Gradio queue join response is not valid JSON.") from exc

        if not isinstance(event_payload, dict) or "event_id" not in event_payload:
            raise ValueError("Gradio queue join response is missing event_id.")

        event_response = requests.get(
            f"{self.endpoint}/gradio_api/queue/data",
            headers={
                "Authorization": self._build_authorization_header(),
                "Accept": "text/event-stream",
            },
            params={"session_hash": session_hash},
            timeout=self.timeout_seconds,
        )
        event_response.raise_for_status()

        lines = [line.strip() for line in event_response.text.splitlines() if line.strip()]
        data_lines = [line for line in lines if line.startswith("data:")]
        if not data_lines:
            raise ValueError("Gradio queue stream did not include a data payload.")

        completed_payload = None
        for data_line in data_lines:
            try:
                payload = json.loads(data_line[len("data:"):].strip())
            except ValueError:
                continue
            if isinstance(payload, dict) and payload.get("msg") == "process_completed":
                completed_payload = payload
                break

        if completed_payload is None:
            raise ValueError("Gradio queue stream did not reach process_completed.")

        output_payload = completed_payload.get("output", {})
        if output_payload.get("error"):
            raise ValueError(f"Gradio queue prediction failed: {output_payload['error']}")

        outputs = output_payload.get("data")
        if not isinstance(outputs, list) or len(outputs) < 2 or not isinstance(outputs[1], dict):
            raise ValueError("Gradio queue result payload has unexpected output structure.")

        result_payload = outputs[1]
        return parse_boxes(
            result_payload,
            boxes_path=self.boxes_path,
            field_map=self.box_field_map,
        )
