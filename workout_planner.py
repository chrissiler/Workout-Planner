
# Chris Siler


import json
import datetime
import os
import matplotlib.pyplot as plt
import requests
import logging
from typing import Dict, List, Optional

class WeightCalculatorService:
    def __init__(self, base_url: str = "http://localhost:5000"):
        self.base_url = base_url

    def calculate_total_weight(self, workouts: List[Dict]) -> Optional[float]:
        try:
            response = requests.post(f"{self.base_url}/total-weight", json=workouts)
            if response.status_code == 200:
                return response.json()['total_weight']
            return None
        except requests.RequestException:
            return None

    def convert_weight(self, weight: float, to_unit: str) -> Optional[float]:
        try:
            response = requests.get(
                f"{self.base_url}/convert-weight",
                params={'weight': weight, 'to_unit': to_unit}
            )
            if response.status_code == 200:
                return response.json()['converted_weight']
            return None
        except requests.RequestException:
            return None

    def calculate_strength_progress(self, current_weight: float, initial_weight: float) -> Optional[float]:
        try:
            response = requests.get(
                f"{self.base_url}/strength-progress",
                params={'current_weight': current_weight, 'initial_weight': initial_weight}
            )
            if response.status_code == 200:
                return response.json()['weight_difference']
            return None
        except requests.RequestException:
            return None


class ImageServiceException(Exception):
    """Custom exception for image service errors"""

    def __init__(self, message, status_code=None, original_error=None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.original_error = original_error

    def __str__(self):
        return f"{self.message} (Status: {self.status_code})"


class ExerciseImageService:
    def __init__(self, base_url: str = "http://localhost:5001", config_path: str = "image_service_config.json"):
        self.base_url = base_url
        self.config_path = config_path
        self.timeout = 5
        self._load_config()

    def _load_config(self):
        """Load service configuration from file"""
        try:
            if os.path.exists(self.config_path):
                with open(self.config_path, 'r') as f:
                    config = json.load(f)
                    self.base_url = config.get('base_url', self.base_url)
                    self.timeout = config.get('timeout', self.timeout)
        except Exception as e:
            logging.warning(f"Failed to load image service config: {e}")

    def _make_request(self, method, endpoint, **kwargs):
        """Make HTTP request with error handling"""
        try:
            response = requests.request(
                method,
                f"{self.base_url}/{endpoint}",
                timeout=self.timeout,
                **kwargs
            )
            response.raise_for_status()
            return response.json()
        except requests.Timeout:
            raise ImageServiceException("Image service timeout", status_code=408)
        except requests.ConnectionError:
            raise ImageServiceException("Image service unavailable", status_code=503)
        except requests.RequestException as e:
            raise ImageServiceException(
                f"Image service error: {str(e)}",
                status_code=getattr(e.response, 'status_code', 500),
                original_error=e
            )

    def get_suggested_images(self, exercise: str) -> List[str]:
        """Get suggested images with error handling"""
        try:
            return self._make_request('GET', f"suggested-images/{exercise}")
        except ImageServiceException as e:
            logging.error(f"Failed to get suggested images: {e}")
            return []

    def upload_image(self, exercise: str, image_file) -> Optional[str]:
        """Upload image with error handling"""
        try:
            files = {'file': image_file}
            result = self._make_request('POST', f"upload/{exercise}", files=files)
            return result.get('filename')
        except ImageServiceException as e:
            logging.error(f"Failed to upload image: {e}")
            return None

    def get_exercise_images(self, exercise: str) -> List[str]:
        """Get exercise images with error handling"""
        try:
            return self._make_request('GET', f"images/{exercise}")
        except ImageServiceException as e:
            logging.error(f"Failed to get exercise images: {e}")
            return []

    def delete_image(self, exercise: str, filename: str) -> bool:
        """Delete image with error handling"""
        try:
            self._make_request('DELETE', f"delete/{exercise}/{filename}")
            return True
        except ImageServiceException as e:
            logging.error(f"Failed to delete image: {e}")
            return False


class ExerciseVideoService:
    def __init__(self, base_url: str = "http://localhost:5002"):
        self.base_url = base_url

    def get_exercise_video(self, exercise: str) -> Optional[dict]:
        try:
            response = requests.get(f"{self.base_url}/exercise-video/{exercise}")
            if response.status_code == 200:
                return response.json()
            return None
        except requests.RequestException:
            return None


class ExerciseCategoryService:
    def __init__(self, base_url: str = "http://localhost:5003"):
        self.base_url = base_url

    def get_categories(self) -> Optional[Dict]:
        try:
            response = requests.get(f"{self.base_url}/categories")
            if response.status_code == 200:
                return response.json()
            return None
        except requests.RequestException:
            return None

    def create_custom_category(self, name: str, subcategories: List[str] = None) -> bool:
        try:
            data = {
                'name': name,
                'subcategories': subcategories or []
            }
            response = requests.post(f"{self.base_url}/categories/custom", json=data)
            return response.status_code == 200
        except requests.RequestException:
            return False

    def categorize_exercise(self, exercise: str, categories: List[str]) -> bool:
        try:
            response = requests.post(
                f"{self.base_url}/exercise/categorize/{exercise}",
                json={'categories': categories}
            )
            return response.status_code == 200
        except requests.RequestException:
            return False

    def search_exercises(self, category: str = None, muscle_group: str = None) -> List[str]:
        try:
            params = {}
            if category:
                params['category'] = category
            if muscle_group:
                params['muscle_group'] = muscle_group

            response = requests.get(f"{self.base_url}/exercise/search", params=params)
            if response.status_code == 200:
                return response.json().get('exercises', [])
            return []
        except requests.RequestException:
            return []



class WorkoutPlanner:
    def __init__(self):
        self.setup_logging()
        self.exercises = {}
        self.templates = {}
        self.progress_tracker = {}
        self.action_history = []
        self.weight_calculator = WeightCalculatorService()
        self.image_service = ExerciseImageService()
        self.video_service = ExerciseVideoService()
        self.category_service = ExerciseCategoryService()
        self.load_data()

    def setup_logging(self):
        try:
            logging.basicConfig(
                filename='workout_planner.log',
                level=logging.INFO,
                format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
            )
        except Exception as e:
            print(f"Warning: Failed to initialize logging: {e}")

    def load_data(self):
        for filename, attribute in [
            ('exercises.json', 'exercises'),
            ('templates.json', 'templates'),
            ('progress.json', 'progress_tracker')
        ]:
            if os.path.exists(filename):
                with open(filename, 'r') as f:
                    setattr(self, attribute, json.load(f))

    def save_data(self):
        self._create_backup()
        for filename, attribute in [
            ('exercises.json', 'exercises'),
            ('templates.json', 'templates'),
            ('progress.json', 'progress_tracker')
        ]:
            with open(filename, 'w') as f:
                json.dump(getattr(self, attribute), f)

    def _create_backup(self):
        backup_dir = 'backups'
        if not os.path.exists(backup_dir):
            os.makedirs(backup_dir)
        timestamp = datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
        for filename in ['exercises.json', 'templates.json', 'progress.json']:
            if os.path.exists(filename):
                backup_file = f"{backup_dir}/{timestamp}_{filename}"
                with open(filename, 'r') as src, open(backup_file, 'w') as dst:
                    dst.write(src.read())

    def edit_exercise(self):
        print("\n===--Edit Exercise--===")
        print("Available exercises:")
        for ex in sorted(self.exercises.keys()):
            print(f"- {ex}")

        name = input("\nEnter exercise name to edit: ")
        if name not in self.exercises:
            print("Exercise not found!")
            return

        print("\nEdit options:")
        print("1. Category")
        print("2. Default reps")
        print("3. Default weight")
        print("4. Back to main menu")

        choice = input("Enter choice (1-4): ")
        if choice == '1':
            new_category = input("Enter new category: ")
            self.exercises[name]['category'] = new_category
        elif choice == '2':
            new_reps = int(input("Enter new default reps: "))
            self.exercises[name]['default_reps'] = new_reps
        elif choice == '3':
            new_weight = float(input("Enter new default weight: "))
            self.exercises[name]['default_weight'] = new_weight

        self.save_data()
        print("Exercise updated successfully!")

    def delete_exercise(self):
        print("\n===--Delete Exercise--===")
        print("WARNING: Deleting an exercise will permanently remove all associated progress data!")

        name = input("Enter exercise name to delete: ")
        if name not in self.exercises:
            print("Exercise not found!")
            return

        confirm = input(f"Are you sure you want to delete '{name}'? (yes/no): ")
        if confirm.lower() == 'yes':
            del self.exercises[name]
            if name in self.progress_tracker:
                del self.progress_tracker[name]
            self.save_data()
            print(f"Exercise '{name}' deleted successfully!")

    def view_templates(self):
        print("\n===--Workout Templates--===")
        if not self.templates:
            print("No templates available.")
            return

        print("Available templates:")
        for template in sorted(self.templates.keys()):
            print(f"\n{template}:")
            for exercise in self.templates[template]:
                print(f"  - {exercise['exercise']}: {exercise['sets']} sets of {exercise['reps']} reps")

    def restore_backup(self):
        backup_dir = 'backups'
        if not os.path.exists(backup_dir):
            print("No backups available!")
            return

        backups = sorted(os.listdir(backup_dir))
        if not backups:
            print("No backups available!")
            return

        print("\n===--Available Backups--===")
        for i, backup in enumerate(backups[-5:], 1):
            print(f"{i}. {backup}")

        choice = input("\nEnter backup number to restore (or 'cancel'): ")
        if choice.lower() == 'cancel':
            return

        try:
            backup_name = backups[-5:][int(choice) - 1]
            for filename in ['exercises.json', 'templates.json', 'progress.json']:
                backup_file = f"{backup_dir}/{backup_name}"
                if os.path.exists(backup_file):
                    with open(backup_file, 'r') as src, open(filename, 'w') as dst:
                        dst.write(src.read())
            print("Backup restored successfully!")
            self.load_data()
        except (IndexError, ValueError):
            print("Invalid backup selection!")

    def show_help(self):
        print("\n===--Workout Planner Help--===")
        print("\nFeature Benefits:")
        print("1. Add Exercise: Create custom exercises with your preferred settings")
        print("2. Edit Exercise: Modify existing exercises as your needs change")
        print("3. Create Template: Group exercises for efficient workout planning")
        print("4. Record Workout: Track your progress to stay motivated")
        print("5. View Progress: Visualize your improvements over time")
        print("6. Restore Backup: Recover previous versions if needed")

        input("\nPress Enter to continue...")

    def add_exercise(self):
        print("\n===--Add New Exercise--===")
        print("(Enter 'back' at any time to return to main menu)")

        name = input("Enter exercise name: ")
        if name.lower() == 'back': return

        print("\nAvailable categories:")
        print("1. Strength  2. Cardio  3. Flexibility  4. Custom")
        category = input("Choose category (1-4 or enter custom name): ")
        if category.lower() == 'back': return

        try:
            default_reps = int(input("Enter default reps (or 0 if not applicable): "))
            default_weight = float(input("Enter default weight in lbs (or 0 if not applicable): "))
        except ValueError:
            print("Invalid input. Using default values.")
            default_reps = 0
            default_weight = 0


        print("\nWould you like to add a demonstration video? (yes/no)")
        if input().lower() == 'yes':
            videos = self.video_service.get_exercise_video(name)
            if videos and 'videos' in videos:
                print("\nAvailable videos:")
                for i, video in enumerate(videos['videos'], 1):
                    print(f"{i}. {video['title']}")
                try:
                    choice = int(input("\nSelect video number (0 to skip): "))
                    if 0 < choice <= len(videos['videos']):
                        video_data = videos['videos'][choice - 1]
                    else:
                        video_data = None
                except ValueError:
                    video_data = None
            else:
                print("No videos found.")
                video_data = None
        else:
            video_data = None

        print(f"\nConfirm exercise details:")
        print(f"Name: {name}")
        print(f"Category: {category}")
        print(f"Default reps: {default_reps}")
        print(f"Default weight: {default_weight}")
        if video_data:
            print(f"Video: {video_data['title']}")

        if input("\nSave this exercise? (yes/no): ").lower() != 'yes':
            print("Exercise not saved.")
            return

        self.exercises[name] = {
            'category': category,
            'default_reps': default_reps,
            'default_weight': default_weight,
            'video': video_data
        }
        self.save_data()
        print(f"\nExercise '{name}' added successfully!")

    def create_template(self):
        print("\n===--Create Workout Template--===")
        name = input("Enter template name: ")
        exercises = []

        while True:
            print("\nAvailable exercises:")
            for ex in self.exercises:
                print(f"- {ex}")

            ex_name = input("\nEnter exercise name (or 'done' to finish): ")
            if ex_name.lower() == 'done':
                break

            if ex_name in self.exercises:
                sets = int(input("Enter number of sets: "))
                reps = int(input("Enter number of reps: "))
                exercises.append({
                    "exercise": ex_name,
                    "sets": sets,
                    "reps": reps
                })
            else:
                print("Exercise not found!")

        self.templates[name] = exercises
        self.save_data()
        print(f"\nTemplate '{name}' created successfully!")

    def record_workout(self):
        print("\n===--Record Workout--===")
        if not self.exercises:
            print("No exercises available. Please add exercises first.")
            return

        print("Available exercises:")
        for ex in sorted(self.exercises.keys()):
            print(f"- {ex}")

        exercise_name = input("\nEnter exercise name: ")
        if exercise_name not in self.exercises:
            print("Exercise not found!")
            return

        try:
            weight = float(input("Enter weight used (lbs): "))
            reps = int(input("Enter reps completed: "))


            total_weight = self.weight_calculator.calculate_total_weight([
                {'weight': weight, 'reps': reps}
            ])


            weight_in_kg = self.weight_calculator.convert_weight(weight, 'kg')


            if exercise_name in self.progress_tracker and self.progress_tracker[exercise_name]:
                initial_weight = self.progress_tracker[exercise_name][0]['weight']
                progress = self.weight_calculator.calculate_strength_progress(weight, initial_weight)
                progress_message = f"\nStrength progress: {progress} lbs" if progress is not None else ""
            else:
                progress_message = ""

            date = datetime.datetime.now().strftime('%Y-%m-%d')

            if exercise_name not in self.progress_tracker:
                self.progress_tracker[exercise_name] = []

            self.progress_tracker[exercise_name].append({
                'date': date,
                'weight': weight,
                'weight_kg': weight_in_kg,
                'reps': reps,
                'total_weight_lifted': total_weight
            })

            self.save_data()
            print("\nWorkout recorded successfully!")
            if total_weight:
                print(f"Total weight lifted: {total_weight} lbs")
            if weight_in_kg:
                print(f"Weight in kg: {weight_in_kg} kg")
            if progress_message:
                print(progress_message)
        except ValueError:
            print("Invalid input. Please enter numbers only.")
    def view_progress(self):
        print("\n===--View Progress--===")
        if not self.progress_tracker:
            print("No progress data available!")
            return

        print("Available exercises with progress data:")
        for ex in sorted(self.progress_tracker.keys()):
            print(f"- {ex}")

        exercise_name = input("\nEnter exercise name to view progress: ")
        if exercise_name in self.progress_tracker:
            data = self.progress_tracker[exercise_name]
            dates = [entry['date'] for entry in data]
            weights = [entry['weight'] for entry in data]

            plt.figure(figsize=(10, 6))
            plt.plot(dates, weights, marker='o')
            plt.title(f'Progress for {exercise_name}')
            plt.xlabel('Date')
            plt.ylabel('Weight (lbs)')
            plt.xticks(rotation=45)
            plt.tight_layout()
            plt.show()
        else:
            print("No progress data found for this exercise!")

    def exit_program(self):
        print("\nSaving data...")
        self.save_data()
        print("Goodbye!")
        exit()

    def manage_exercise_images(self):
        print("\n===--Manage Exercise Images--===")
        if not self.exercises:
            print("No exercises available. Please add exercises first.")
            return

        print("Available exercises:")
        for ex in sorted(self.exercises.keys()):
            print(f"- {ex}")

        exercise = input("\nEnter exercise name: ")
        if exercise not in self.exercises:
            print("Exercise not found!")
            return

        while True:
            print("\nImage Management Options:")
            print("1. View/Select suggested images")
            print("2. Upload custom image")
            print("3. View current images")
            print("4. Delete image")
            print("5. Back to main menu")

            choice = input("\nEnter choice (1-5): ")

            if choice == '1':
                try:
                    response = requests.get(f"{self.image_service.base_url}/suggested-images/{exercise}")
                    if response.status_code == 200:
                        images = response.json().get('images', [])
                        if images:
                            print("\nAvailable images:")
                            for i, image in enumerate(images, 1):
                                print(f"\nImage {i}:")
                                print(f"Title: {image.get('title', 'No title')}")
                                print(f"URL: {image.get('url', 'No URL')}")

                            try:
                                selection = int(input("\nSelect image number to save (0 to cancel): "))
                                if 0 < selection <= len(images):
                                    selected_image = images[selection - 1]
                                    if 'images' not in self.exercises[exercise]:
                                        self.exercises[exercise]['images'] = []
                                    self.exercises[exercise]['images'].append({
                                        'url': selected_image['url'],
                                        'title': selected_image['title']
                                    })
                                    self.save_data()
                                    print("Image saved successfully!")
                                elif selection != 0:
                                    print("Invalid selection!")
                            except ValueError:
                                print("Invalid input! Please enter a number.")
                        else:
                            print("No suggested images found.")
                    else:
                        print("Failed to retrieve suggested images.")
                except requests.RequestException as e:
                    print(f"Error connecting to image service: {e}")

            elif choice == '2':
                image_path = input("Enter image file path: ")
                try:
                    with open(image_path, 'rb') as f:
                        files = {'file': f}
                        response = requests.post(
                            f"{self.image_service.base_url}/upload/{exercise}",
                            files=files
                        )
                        if response.status_code == 200:
                            print("Image uploaded successfully!")
                        else:
                            print("Failed to upload image.")
                except FileNotFoundError:
                    print("File not found!")
                except Exception as e:
                    print(f"Error uploading image: {e}")

            elif choice == '3':
                if 'images' in self.exercises[exercise] and self.exercises[exercise]['images']:
                    print("\nCurrent images:")
                    for i, img in enumerate(self.exercises[exercise]['images'], 1):
                        print(f"\nImage {i}:")
                        print(f"Title: {img.get('title', 'No title')}")
                        print(f"URL: {img.get('url', 'No URL')}")
                else:
                    print("No images associated with this exercise.")

            elif choice == '4':
                if 'images' in self.exercises[exercise] and self.exercises[exercise]['images']:
                    print("\nSelect image to delete:")
                    for i, img in enumerate(self.exercises[exercise]['images'], 1):
                        print(f"\nImage {i}:")
                        print(f"Title: {img.get('title', 'No title')}")
                        print(f"URL: {img.get('url', 'No URL')}")

                    try:
                        selection = int(input("\nEnter image number to delete (0 to cancel): "))
                        if 0 < selection <= len(self.exercises[exercise]['images']):
                            del self.exercises[exercise]['images'][selection - 1]
                            self.save_data()
                            print("Image deleted successfully!")
                        elif selection != 0:
                            print("Invalid selection!")
                    except ValueError:
                        print("Invalid input! Please enter a number.")
                else:
                    print("No images to delete.")

            elif choice == '5':
                break

    def manage_exercise_video(self):
        print("\n===--Manage Exercise Video--===")
        print("Available exercises:")
        for ex in sorted(self.exercises.keys()):
            print(f"- {ex}")

        name = input("\nEnter exercise name: ")
        if name not in self.exercises:
            print("Exercise not found!")
            return

        print("\nCurrent video:", end=" ")
        if 'video' in self.exercises[name] and self.exercises[name]['video']:
            print(f"\nTitle: {self.exercises[name]['video']['title']}")
            print(f"URL: {self.exercises[name]['video']['url']}")
        else:
            print("None")

        print("\nOptions:")
        print("1. Add/Change video")
        print("2. Remove video")
        print("3. Back")

        choice = input("\nEnter choice (1-3): ")

        if choice == '1':
            videos = self.video_service.get_exercise_video(name)
            if videos and 'videos' in videos:
                print("\nAvailable videos:")
                for i, video in enumerate(videos['videos'], 1):
                    print(f"{i}. {video['title']}")
                try:
                    video_choice = int(input("\nSelect video number (0 to cancel): "))
                    if 0 < video_choice <= len(videos['videos']):
                        self.exercises[name]['video'] = videos['videos'][video_choice - 1]
                        self.save_data()
                        print("Video updated successfully!")
                    else:
                        print("No changes made.")
                except ValueError:
                    print("Invalid input. No changes made.")
            else:
                print("No videos found.")

        elif choice == '2':
            if 'video' in self.exercises[name]:
                del self.exercises[name]['video']
                self.save_data()
                print("Video removed successfully!")
            else:
                print("No video to remove.")

    def manage_categories(self):
        while True:
            print("\n===--Category Management--===")
            print("1. View Categories")
            print("2. Create Custom Category")
            print("3. Categorize Exercise")
            print("4. Search Exercises by Category")
            print("5. Back to Main Menu")

            choice = input("\nEnter choice (1-5): ")

            if choice == '1':
                categories = self.category_service.get_categories()
                if categories:
                    print("\nStandard Categories:")
                    for category, subcats in categories['standard_categories'].items():
                        print(f"\n{category.title()}:")
                        for subcat in subcats:
                            print(f"  - {subcat}")

                    print("\nCustom Categories:")
                    for category, subcats in categories['custom_categories'].items():
                        print(f"\n{category.title()}:")
                        for subcat in subcats:
                            print(f"  - {subcat}")
                else:
                    print("Failed to retrieve categories.")

            elif choice == '2':
                name = input("Enter category name: ")
                subcats = []
                while True:
                    subcat = input("Enter subcategory (or 'done' to finish): ")
                    if subcat.lower() == 'done':
                        break
                    subcats.append(subcat)

                if self.category_service.create_custom_category(name, subcats):
                    print("Custom category created successfully!")
                else:
                    print("Failed to create custom category.")

            elif choice == '3':
                print("\nAvailable exercises:")
                for ex in sorted(self.exercises.keys()):
                    print(f"- {ex}")

                exercise = input("\nEnter exercise name: ")
                if exercise not in self.exercises:
                    print("Exercise not found!")
                    continue

                categories = self.category_service.get_categories()
                if not categories:
                    print("Failed to retrieve categories.")
                    continue

                print("\nAvailable categories:")
                all_categories = list(categories['standard_categories'].keys()) + \
                                 list(categories['custom_categories'].keys())
                for i, cat in enumerate(all_categories, 1):
                    print(f"{i}. {cat}")

                selected_cats = []
                while True:
                    try:
                        idx = int(input("\nSelect category number (0 to finish): "))
                        if idx == 0:
                            break
                        if 1 <= idx <= len(all_categories):
                            selected_cats.append(all_categories[idx - 1])
                    except ValueError:
                        print("Invalid input!")

                if self.category_service.categorize_exercise(exercise, selected_cats):
                    print("Exercise categorized successfully!")
                else:
                    print("Failed to categorize exercise.")

            elif choice == '4':
                print("\nSearch by:")
                print("1. Category")
                print("2. Muscle Group")
                search_choice = input("Enter choice (1-2): ")

                if search_choice == '1':
                    category = input("Enter category name: ")
                    exercises = self.category_service.search_exercises(category=category)
                elif search_choice == '2':
                    muscle_group = input("Enter muscle group: ")
                    exercises = self.category_service.search_exercises(muscle_group=muscle_group)
                else:
                    print("Invalid choice!")
                    continue

                if exercises:
                    print("\nMatching exercises:")
                    for ex in exercises:
                        print(f"- {ex}")
                else:
                    print("No matching exercises found.")

            elif choice == '5':
                break

def main():
    planner = WorkoutPlanner()

    while True:
        print("\nThis is the main menu. You can add, edit, and delete exercises, create new templates for your workouts, log and record a current workout, and view your progress. Type 12 for more information.")
        print("\n===--Workout Planner Menu--===")
        print("1. Add New Exercise")
        print("2. Edit Exercise")
        print("3. Delete Exercise")
        print("4. Create Workout Template")
        print("5. View Templates")
        print("6. Record Workout")
        print("7. View Progress")
        print("8. Restore Backup")
        print("9. Manage Exercise Images")
        print("10. Manage Exercise Video")
        print("11. Manage Categories")
        print("12. Help")
        print("13. Exit")

        choice = input("\nEnter your choice (1-13): ")

        actions = {
            '1': planner.add_exercise,
            '2': planner.edit_exercise,
            '3': planner.delete_exercise,
            '4': planner.create_template,
            '5': planner.view_templates,
            '6': planner.record_workout,
            '7': planner.view_progress,
            '8': planner.restore_backup,
            '9': planner.manage_exercise_images,
            '10': planner.manage_exercise_video,
            '11': planner.manage_categories,
            '12': planner.show_help,
            '13': planner.exit_program
        }

        if choice in actions:
            actions[choice]()
        else:
            print("\nInvalid choice - Please try again.")


if __name__ == "__main__":
    main()