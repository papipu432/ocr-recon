import cv2
import numpy as np
from PIL import Image
import io
from app.core.config import settings


def deskew_image(image: np.ndarray) -> np.ndarray:
    """Deskew an image to improve OCR accuracy"""
    if not settings.DESKEW_ENABLED:
        return image
    
    # Convert to grayscale
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    
    # Threshold the image
    _, thresh = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    
    # Find contours
    coords = np.column_stack(np.where(thresh > 0))
    
    if len(coords) < 10:
        return image
    
    # Calculate angle
    angle = cv2.minAreaRect(coords)[-1]
    
    # Adjust angle
    if angle < -45:
        angle = -(90 + angle)
    else:
        angle = -angle
    
    # Get image center and rotation matrix
    (h, w) = image.shape[:2]
    center = (w // 2, h // 2)
    M = cv2.getRotationMatrix2D(center, angle, 1.0)
    
    # Rotate image
    rotated = cv2.warpAffine(
        image, 
        M, 
        (w, h),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE
    )
    
    return rotated


def denoise_image(image: np.ndarray) -> np.ndarray:
    """Remove noise from image to improve OCR accuracy"""
    if not settings.DENOISE_ENABLED:
        return image
    
    # Apply non-local means denoising
    denoised = cv2.fastNlMeansDenoisingColored(image, None, 10, 10, 7, 21)
    
    return denoised


def preprocess_image(image_bytes: bytes) -> tuple[np.ndarray, str]:
    """
    Preprocess image for OCR:
    1. Convert to OpenCV format
    2. Deskew
    3. Denoise
    4. Convert to base64 for API
    """
    # Convert bytes to numpy array
    nparr = np.frombuffer(image_bytes, np.uint8)
    image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    if image is None:
        raise ValueError("Failed to decode image")
    
    # Preprocess
    processed = deskew_image(image)
    processed = denoise_image(processed)
    
    # Convert to base64
    _, buffer = cv2.imencode('.png', processed)
    base64_image = buffer.decode('utf-8')
    
    return processed, base64_image


def pdf_to_images(pdf_path: str, dpi: int = None) -> list[bytes]:
    """Convert PDF pages to images"""
    from pdf2image import convert_from_path
    
    if dpi is None:
        dpi = settings.IMAGE_DPI
    
    images = convert_from_path(pdf_path, dpi=dpi)
    image_bytes_list = []
    
    for image in images:
        # Convert PIL image to bytes
        img_byte_arr = io.BytesIO()
        image.save(img_byte_arr, format='PNG')
        image_bytes_list.append(img_byte_arr.getvalue())
    
    return image_bytes_list
