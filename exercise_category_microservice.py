
# Chris Siler

from flask import Flask, request, jsonify
import json
import os
from typing import List, Dict, Optional
import logging

app = Flask(__name__)


# Configuration
class Config:
    CATEGORIES_FILE = 'exercise_categories.json'
    CUSTOM_CATEGORIES_FILE = 'custom_categories.json'
    EXERCISE_MAPPINGS_FILE = 'exercise_mappings.json'

    DEFAULT_CATEGORIES = {
        "strength": ["chest", "back", "shoulders", "biceps", "triceps", "legs", "core"],
        "cardio": ["running", "cycling", "swimming", "rowing", "hiit"],
        "flexibility": ["stretching", "yoga", "mobility"],
        "functional": ["balance", "coordination", "agility"]
    }

    MUSCLE_GROUPS = {
        "chest": ["upper chest", "lower chest", "inner chest"],
        "back": ["upper back", "lower back", "lats"],
        "shoulders": ["front deltoids", "side deltoids", "rear deltoids"],
        "legs": ["quadriceps", "hamstrings", "calves", "glutes"],
        "arms": ["biceps", "triceps", "forearms"],
        "core": ["abs", "obliques", "lower back"]
    }


class CategoryManager:
    def __init__(self):
        self.categories = self._load_data(Config.CATEGORIES_FILE, Config.DEFAULT_CATEGORIES)
        self.custom_categories = self._load_data(Config.CUSTOM_CATEGORIES_FILE, {})
        self.exercise_mappings = self._load_data(Config.EXERCISE_MAPPINGS_FILE, {})

    def _load_data(self, filename: str, default_data: Dict) -> Dict:
        if os.path.exists(filename):
            try:
                with open(filename, 'r') as f:
                    return json.load(f)
            except json.JSONDecodeError:
                return default_data
        return default_data

    def _save_data(self, data: Dict, filename: str) -> None:
        with open(filename, 'w') as f:
            json.dump(data, f)

    def save_all(self):
        self._save_data(self.categories, Config.CATEGORIES_FILE)
        self._save_data(self.custom_categories, Config.CUSTOM_CATEGORIES_FILE)
        self._save_data(self.exercise_mappings, Config.EXERCISE_MAPPINGS_FILE)


category_manager = CategoryManager()


@app.route('/categories', methods=['GET'])
def get_categories():
    return jsonify({
        'standard_categories': category_manager.categories,
        'custom_categories': category_manager.custom_categories
    })


@app.route('/categories/custom', methods=['POST'])
def create_custom_category():
    data = request.get_json()
    if not data or 'name' not in data:
        return jsonify({'error': 'Category name required'}), 400

    name = data['name'].lower()
    subcategories = data.get('subcategories', [])

    if name in category_manager.categories or name in category_manager.custom_categories:
        return jsonify({'error': 'Category already exists'}), 400

    category_manager.custom_categories[name] = subcategories
    category_manager.save_all()
    return jsonify({'message': 'Custom category created', 'category': name})


@app.route('/exercise/categorize/<exercise_name>', methods=['POST'])
def categorize_exercise(exercise_name):
    data = request.get_json()
    if not data or 'categories' not in data:
        return jsonify({'error': 'Categories required'}), 400

    categories = data['categories']
    exercise_name = exercise_name.lower()

    # Validate categories
    all_categories = {**category_manager.categories, **category_manager.custom_categories}
    invalid_categories = [cat for cat in categories if cat not in all_categories]

    if invalid_categories:
        return jsonify({'error': f'Invalid categories: {invalid_categories}'}), 400

    category_manager.exercise_mappings[exercise_name] = categories
    category_manager.save_all()
    return jsonify({'message': 'Exercise categorized successfully'})


@app.route('/exercise/search', methods=['GET'])
def search_exercises():
    category = request.args.get('category', '').lower()
    muscle_group = request.args.get('muscle_group', '').lower()

    if not category and not muscle_group:
        return jsonify({'error': 'Category or muscle group required'}), 400

    matching_exercises = []
    for exercise, categories in category_manager.exercise_mappings.items():
        if category and category in categories:
            matching_exercises.append(exercise)
        elif muscle_group and muscle_group in Config.MUSCLE_GROUPS:
            if any(cat in Config.MUSCLE_GROUPS[muscle_group] for cat in categories):
                matching_exercises.append(exercise)

    return jsonify({'exercises': matching_exercises})


@app.route('/muscle-groups', methods=['GET'])
def get_muscle_groups():
    return jsonify(Config.MUSCLE_GROUPS)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5003, debug=True)