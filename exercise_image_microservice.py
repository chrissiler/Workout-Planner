
# Chris Siler

from flask import Flask, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename
from PIL import Image
import os
import json
import requests
import uuid

app = Flask(__name__)

# Configuration
UPLOAD_FOLDER = 'exercise_images'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
DEFAULT_IMAGE_SIZE = (800, 800)
USER_PREFERENCES_FILE = 'user_preferences.json'

# Create necessary directories
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

# Example exercise image suggestions
DEFAULT_EXERCISE_IMAGES = {
    'pushup': [
        'https://example.com/pushup1.jpg',
        'https://example.com/pushup2.jpg'
    ],
    'squat': [
        'https://example.com/squat1.jpg',
        'https://example.com/squat2.jpg'
    ]
}


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def load_user_preferences():
    if os.path.exists(USER_PREFERENCES_FILE):
        with open(USER_PREFERENCES_FILE, 'r') as f:
            return json.load(f)
    return {}


def save_user_preferences(preferences):
    with open(USER_PREFERENCES_FILE, 'w') as f:
        json.dump(preferences, f)


@app.route('/suggested-images/<exercise>', methods=['GET'])
def get_suggested_images(exercise):
    """Get suggested images for an exercise"""
    if exercise in DEFAULT_EXERCISE_IMAGES:
        return jsonify({
            'success': True,
            'images': DEFAULT_EXERCISE_IMAGES[exercise]
        })
    return jsonify({
        'success': False,
        'error': 'No suggested images found for this exercise'
    })


@app.route('/upload/<exercise>', methods=['POST'])
def upload_image(exercise):
    """Upload a new image for an exercise"""
    if 'file' not in request.files:
        return jsonify({
            'success': False,
            'error': 'No file provided'
        })

    file = request.files['file']
    if file.filename == '':
        return jsonify({
            'success': False,
            'error': 'No file selected'
        })

    if file and allowed_file(file.filename):
        # Generate unique filename
        filename = secure_filename(f"{exercise}_{str(uuid.uuid4())}.{file.filename.rsplit('.', 1)[1].lower()}")
        filepath = os.path.join(UPLOAD_FOLDER, filename)

        # Save and process image
        try:
            image = Image.open(file)
            image.thumbnail(DEFAULT_IMAGE_SIZE)
            image.save(filepath)

            # Update user preferences
            preferences = load_user_preferences()
            if exercise not in preferences:
                preferences[exercise] = []
            preferences[exercise].append(filename)
            save_user_preferences(preferences)

            return jsonify({
                'success': True,
                'filename': filename
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': f'Error processing image: {str(e)}'
            })

    return jsonify({
        'success': False,
        'error': 'Invalid file type'
    })


@app.route('/images/<exercise>', methods=['GET'])
def get_exercise_images(exercise):
    """Get all images associated with an exercise"""
    preferences = load_user_preferences()
    if exercise in preferences:
        return jsonify({
            'success': True,
            'images': preferences[exercise]
        })
    return jsonify({
        'success': False,
        'error': 'No images found for this exercise'
    })


@app.route('/image/<filename>')
def get_image(filename):
    """Retrieve a specific image"""
    return send_from_directory(UPLOAD_FOLDER, filename)


@app.route('/delete/<exercise>/<filename>', methods=['DELETE'])
def delete_image(exercise, filename):
    """Delete an image associated with an exercise"""
    preferences = load_user_preferences()
    if exercise in preferences and filename in preferences[exercise]:
        try:
            # Remove from preferences
            preferences[exercise].remove(filename)
            save_user_preferences(preferences)

            # Delete file
            filepath = os.path.join(UPLOAD_FOLDER, filename)
            if os.path.exists(filepath):
                os.remove(filepath)

            return jsonify({
                'success': True,
                'message': 'Image deleted successfully'
            })
        except Exception as e:
            return jsonify({
                'success': False,
                'error': f'Error deleting image: {str(e)}'
            })

    return jsonify({
        'success': False,
        'error': 'Image not found'
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001, debug=True)