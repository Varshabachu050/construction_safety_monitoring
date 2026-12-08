import uuid

import cv2
from werkzeug.utils import secure_filename

import config
from database import db
from vision.video_processor import video_info


def save_upload(file, media_type, use_zones=True):
    """Validate and store an uploaded file, return the new videos.id."""
    if file is None or not file.filename:
        raise ValueError("Choose a file first")

    allowed = config.IMAGE_EXTENSIONS if media_type == "image" else config.VIDEO_EXTENSIONS
    extension = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
    if extension not in allowed:
        raise ValueError(f"Allowed file types: {', '.join(sorted(allowed))}")

    folder = config.IMAGE_DIR if media_type == "image" else config.VIDEO_DIR
    stored_name = f"{uuid.uuid4().hex}.{extension}"
    path = folder / stored_name
    file.save(path)

    # the extension is not enough, make sure OpenCV can decode it
    if media_type == "image":
        readable = cv2.imread(str(path)) is not None
    else:
        readable = video_info(path)["readable"]
    if not readable:
        path.unlink(missing_ok=True)
        raise ValueError(f"The file is not a readable {media_type}")

    if media_type == "video" and config.MAX_VIDEO_SECONDS:
        info = video_info(path)
        seconds = info["frame_count"] / info["fps"] if info["fps"] else 0
        if seconds > config.MAX_VIDEO_SECONDS:
            path.unlink(missing_ok=True)
            raise ValueError(f"Video is {seconds:.0f} s long; this server accepts at most "
                             f"{config.MAX_VIDEO_SECONDS} s. Please trim it and try again.")

    return db.insert("videos", {
        "media_type": media_type,
        "original_name": secure_filename(file.filename) or stored_name,
        "stored_name": stored_name,
        "use_zones": int(use_zones),
    })
