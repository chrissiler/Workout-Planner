from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup
import os
import logging
import re

app = Flask(__name__)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class Config:
    HEADERS = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
    }


def search_exercise_images(exercise_name):
    try:
        search_url = f"https://www.google.com/search?q={exercise_name}+exercise&tbm=isch"
        response = requests.get(search_url, headers=Config.HEADERS)

        if response.status_code != 200:
            logger.error(f"Failed to fetch images: Status code {response.status_code}")
            return None

        soup = BeautifulSoup(response.text, 'html.parser')

        # Find image URLs in the page source
        images = []
        img_tags = soup.find_all('img')

        for img in img_tags:
            if 'src' in img.attrs:
                src = img['src']
                if src.startswith('http') and not src.startswith('https://www.google.com'):
                    images.append({
                        'url': src,
                        'title': f"{exercise_name} exercise image"
                    })
                    if len(images) >= 5:  # Limit to 5 images
                        break

        # Alternative method using regex if BeautifulSoup doesn't find images
        if not images:
            img_urls = re.findall(r'https?://[^\s<>"]+?(?:jpg|jpeg|png|gif)(?:["\']|\s|>)', response.text)
            for url in img_urls[:5]:
                images.append({
                    'url': url.strip('"\''),
                    'title': f"{exercise_name} exercise image"
                })

        logger.info(f"Found {len(images)} images for {exercise_name}")
        return images

    except Exception as e:
        logger.error(f"Error in search_exercise_images: {str(e)}")
        return None


@app.route('/suggested-images/<exercise>', methods=['GET'])
def get_suggested_images(exercise):
    images = search_exercise_images(exercise)
    if images and len(images) > 0:
        return jsonify({'images': images})
    return jsonify({'error': 'No images found'}), 404


@app.route('/upload/<exercise>', methods=['POST'])
def upload_image(exercise):
    if 'file' not in request.files:
        return jsonify({'error': 'No file provided'}), 400

    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No file selected'}), 400

    try:
        upload_dir = f'uploads/{exercise}'
        os.makedirs(upload_dir, exist_ok=True)

        filename = os.path.join(upload_dir, file.filename)
        file.save(filename)

        return jsonify({
            'success': True,
            'filename': file.filename
        })
    except Exception as e:
        logger.error(f"Upload error: {str(e)}")
        return jsonify({'error': 'Upload failed'}), 500


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy'})


if __name__ == '__main__':
    os.makedirs('uploads', exist_ok=True)
    app.run(host='0.0.0.0', port=5001, debug=True)