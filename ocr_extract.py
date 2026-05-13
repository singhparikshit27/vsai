from PIL import Image
import pytesseract

image_path = "SC3.png"

# Load image
img = Image.open(image_path)

# ocr_extract.py
extracted_text = pytesseract.image_to_string(img)

# clean text
clean_text = extracted_text.strip()

