import os
path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'app', 'app_data.db')
if os.path.exists(path):
    os.remove(path)
    print(f"Deleted: {path}")
else:
    print(f"Not found: {path}")
