
# Chris Siler


from flask import Flask, request, jsonify
import requests
from bs4 import BeautifulSoup
import json
import os
import time
from datetime import datetime
import logging
from functools import wraps
import re

app = Flask(__name__)


class Config:
    CACHE_FILE = 'video_cache.json'
    RATE_LIMIT_WINDOW = 3600
    MAX_REQUESTS = 100
    VIDEO_SEARCH_URL = "https://www.youtube.com/results"


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

rate_limits = {}


def load_cache():
    if os.path.exists(Config.CACHE_FILE):
        try:
            with open(Config.CACHE_FILE, 'r') as f:
                return json.load(f)
        except json.JSONDecodeError:
            return {}
    return {}


def save_cache(cache):
    with open(Config.CACHE_FILE, 'w') as f:
        json.dump(cache, f)


def rate_limit(func):
    @wraps(func)
    def wrapper(*args, **kwargs):
        client_ip = request.remote_addr
        current_time = time.time()

        for ip in list(rate_limits.keys()):
            if current_time - rate_limits[ip]['timestamp'] > Config.RATE_LIMIT_WINDOW:
                del rate_limits[ip]

        if client_ip in rate_limits:
            if rate_limits[client_ip]['count'] >= Config.MAX_REQUESTS:
                return jsonify({
                    'error': 'Rate limit exceeded',
                    'retry_after': int(rate_limits[client_ip]['timestamp'] + Config.RATE_LIMIT_WINDOW - current_time)
                }), 429
            rate_limits[client_ip]['count'] += 1
        else:
            rate_limits[client_ip] = {
                'count': 1,
                'timestamp': current_time
            }

        return func(*args, **kwargs)

    return wrapper


def search_youtube_videos(exercise_name):
    try:
        search_query = f"{exercise_name} exercise demonstration"
        response = requests.get(
            Config.VIDEO_SEARCH_URL,
            params={'search_query': search_query},
            headers={'User-Agent': 'Mozilla/5.0'}
        )

        if response.status_code != 200:
            return None

        soup = BeautifulSoup(response.text, 'html.parser')

        videos = []
        for video in soup.find_all('div', {'class': 'yt-lockup-content'})[:5]:
            title_element = video.find('a', {'class': 'yt-uix-tile-link'})
            if title_element:
                video_id = title_element['href'].split('=')[-1]
                videos.append({
                    'title': title_element.text,
                    'video_id': video_id,
                    'url': f"https://www.youtube.com/watch?v={video_id}",
                    'embed_url': f"https://www.youtube.com/embed/{video_id}"
                })

        return videos
    except Exception as e:
        logger.error(f"Error searching videos: {str(e)}")
        return None


@app.route('/exercise-video/<exercise>', methods=['GET'])
@rate_limit
def get_exercise_video(exercise):
    try:
        cache = load_cache()
        cache_key = exercise.lower()

        if cache_key in cache:
            cached_data = cache[cache_key]
            if time.time() - cached_data['timestamp'] < 86400:
                return jsonify(cached_data['videos'])

        videos = search_youtube_videos(exercise)
        if not videos:
            return jsonify({
                'error': 'No videos found or error occurred'
            }), 404

        cache[cache_key] = {
            'videos': videos,
            'timestamp': time.time()
        }
        save_cache(cache)

        return jsonify(videos)

    except Exception as e:
        logger.error(f"Error processing request: {str(e)}")
        return jsonify({
            'error': 'Internal server error',
            'message': str(e)
        }), 500


@app.route('/health', methods=['GET'])
def health_check():
    return jsonify({'status': 'healthy'})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002, debug=True)